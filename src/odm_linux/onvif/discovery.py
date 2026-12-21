"""WS-Discovery (multicast Probe on 239.255.255.250:3702) for ONVIF devices."""
from __future__ import annotations

import json
import select
import socket
import struct
import threading
import subprocess
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit

MCAST = ("239.255.255.250", 3702)

_PROBE = """<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing" xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" xmlns:dn="http://www.onvif.org/ver10/network/wsdl" xmlns:tds="http://www.onvif.org/ver10/device/wsdl">
<s:Header><a:Action s:mustUnderstand="1">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</a:Action><a:MessageID>urn:uuid:{mid}</a:MessageID><a:ReplyTo><a:Address>http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous</a:Address></a:ReplyTo><a:To s:mustUnderstand="1">urn:schemas-xmlsoap-org:ws:2005:04:discovery</a:To></s:Header>
<s:Body><d:Probe>{types}</d:Probe></s:Body></s:Envelope>"""

_TYPES = ("<d:Types>dn:NetworkVideoTransmitter</d:Types>", "<d:Types>tds:Device</d:Types>", "")


@dataclass
class DiscoveredDevice:
    address: str                      # IP the answer came from
    xaddrs: list[str] = field(default_factory=list)
    scopes: list[str] = field(default_factory=list)
    types: str = ""
    epr: str = ""

    @property
    def xaddr(self) -> str:
        """Prefer the XAddr that matches the answering IP."""
        for x in self.xaddrs:
            if urlsplit(x).hostname == self.address:
                return x
        for x in self.xaddrs:
            h = urlsplit(x).hostname or ""
            if ":" not in h and not h.startswith("169.254."):
                return x
        return self.xaddrs[0] if self.xaddrs else "http://%s/onvif/device_service" % self.address

    @property
    def name(self) -> str:
        return scope_value(self.scopes, "name")

    @property
    def location(self) -> str:
        return scope_value(self.scopes, "location")

    @property
    def hardware(self) -> str:
        return scope_value(self.scopes, "hardware")

    def to_dict(self) -> dict:
        return {"address": self.address, "xaddr": self.xaddr, "name": self.name,
                "hardware": self.hardware, "location": self.location, "types": self.types,
                "epr": self.epr, "xaddrs": self.xaddrs, "scopes": self.scopes}


def scope_value(scopes: list[str], key: str) -> str:
    """Join the values of onvif://www.onvif.org/<key>/... scopes (ODM ScopeHelper)."""
    prefix = "onvif://www.onvif.org/%s/" % key
    vals = [unquote(s[len(prefix):]) for s in scopes if s.lower().startswith(prefix) and len(s) > len(prefix)]
    return ", ".join(vals)


# Interfaces never used for discovery: container bridges and VPNs.
SKIP_IFACE_PREFIXES = ("docker", "br-", "veth", "virbr", "tun", "tap", "wg", "tailscale", "zt")


def _ip_addr() -> list:
    """`ip -j -4 addr` on Linux; on other systems a best-effort equivalent
    (each local IPv4 address with an assumed /24)."""
    import shutil
    if shutil.which("ip"):
        return json.loads(subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True,
                                         text=True, timeout=3).stdout or "[]")
    addrs = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            addrs.add(info[4][0])
    except OSError:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))
        addrs.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return [{"ifname": "if%d" % i, "flags": ["UP"],
             "addr_info": [{"family": "inet", "local": a, "prefixlen": 24}]}
            for i, a in enumerate(sorted(a for a in addrs if not a.startswith("127.")))]


def _usable_iface(itf: dict) -> bool:
    flags = itf.get("flags", [])
    if "UP" not in flags or "LOOPBACK" in flags:
        return False
    return not itf.get("ifname", "").startswith(SKIP_IFACE_PREFIXES)


def local_ipv4() -> list[str]:
    out: list[str] = []
    try:
        data = _ip_addr()
        for itf in data:
            if not _usable_iface(itf):
                continue
            for a in itf.get("addr_info", []):
                if a.get("family") == "inet" and a.get("local") and int(a.get("prefixlen", 24)) < 32:
                    out.append(a["local"])
    except Exception:
        pass
    if not out:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("192.0.2.1", 9))
            out.append(s.getsockname()[0])
            s.close()
        except OSError:
            pass
    return out


def _iface_networks() -> dict[str, str]:
    """local IPv4 address -> its network (CIDR), usable interfaces only."""
    import ipaddress
    out: dict[str, str] = {}
    try:
        data = _ip_addr()
    except Exception:
        return out
    for itf in data:
        if not _usable_iface(itf):
            continue
        for a in itf.get("addr_info", []):
            if a.get("family") == "inet" and a.get("local"):
                out[a["local"]] = str(ipaddress.ip_network("%s/%s" % (a["local"], a.get("prefixlen", 32)), strict=False))
    return out


def local_networks() -> list[str]:
    """Networks of the usable local interfaces, exactly as configured
    (container bridges, VPNs and decoy interfaces are skipped)."""
    import ipaddress
    nets: list[str] = []
    try:
        data = _ip_addr()
    except Exception:
        return nets
    for itf in data:
        if not _usable_iface(itf):
            continue
        for a in itf.get("addr_info", []):
            if a.get("family") != "inet" or not a.get("local"):
                continue
            plen = int(a.get("prefixlen", 24))
            if plen >= 31:
                continue
            net = str(ipaddress.ip_network("%s/%d" % (a["local"], plen), strict=False))
            if net not in nets:
                nets.append(net)
    return nets


def expand_targets(specs: list[str], exclude: list[str] | None = None) -> list[str]:
    """'192.168.0.0/24', '192.168.0.100-120', '192.168.0.5' -> list of IPs,
    minus anything matched by `exclude` (same syntax)."""
    import ipaddress
    out: list[str] = []
    for spec in specs:
        spec = spec.strip()
        if not spec:
            continue
        if "/" in spec:
            net = ipaddress.ip_network(spec, strict=False)
            if net.num_addresses > 4096:
                raise ValueError("network too large to sweep: %s" % spec)
            out.extend(str(h) for h in net.hosts())
        elif "-" in spec:
            base, last = spec.rsplit("-", 1)
            head, first = base.rsplit(".", 1)
            out.extend("%s.%d" % (head, i) for i in range(int(first), int(last) + 1))
        else:
            out.append(spec)
    if exclude:
        drop = set(expand_targets(exclude))
        out = [ip for ip in out if ip not in drop]
    return list(dict.fromkeys(out))


def _parse(data: bytes, src: str) -> DiscoveredDevice | None:
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    dev = None
    for el in root.iter():
        name = el.tag.rsplit("}", 1)[-1]
        if name == "ProbeMatch":
            dev = DiscoveredDevice(address=src)
            for sub in el.iter():
                n = sub.tag.rsplit("}", 1)[-1]
                txt = (sub.text or "").strip()
                if n == "XAddrs":
                    dev.xaddrs = txt.split()
                elif n == "Scopes":
                    dev.scopes = txt.split()
                elif n == "Types":
                    dev.types = txt
                elif n == "Address" and not dev.epr:
                    dev.epr = txt
            break
    return dev


def discover(timeout: float = 3.0, *, interfaces: list[str] | None = None,
             unicast: list[str] | None = None, on_found=None) -> list[DiscoveredDevice]:
    """Probe the LAN. `unicast` adds direct probes to specific IPs (useful across
    subnets where multicast does not travel)."""
    import ipaddress
    # No multicast on a network we probe by unicast anyway. Answers to a
    # multicast probe come back from an address the firewall never saw us
    # contact, so a stateful firewall (or IDS) treats them as unsolicited.
    swept = set()
    if unicast:
        nets = _iface_networks()
        uni = {ipaddress.ip_address(u) for u in unicast if u.count(".") == 3}
        for ip, net in nets.items():
            n = ipaddress.ip_network(net)
            if any(u in n for u in uni):
                swept.add(ip)
    socks = []
    for ip in (interfaces or local_ipv4()):
        if ip in swept:
            continue
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((ip, 0))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, struct.pack("b", 2))
            s.setblocking(False)
            socks.append(s)
        except OSError:
            continue
    usock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    usock.setblocking(False)
    socks.append(usock)
    mine = set(local_ipv4())
    unicast = [ip for ip in (unicast or []) if ip not in mine]

    def send():
        for s in socks[:-1]:
            for t in _TYPES:
                msg = _PROBE.format(mid=uuid.uuid4(), types=t).encode()
                try:
                    s.sendto(msg, MCAST)
                except OSError:
                    pass

    sweeping = threading.Event()

    def sweep():
        # One small datagram per host, paced. Unanswered ARP for absent hosts
        # fills the socket buffer, so retry briefly instead of dropping probes.
        try:
            for rnd in range(2):  # one round measurably misses devices (UDP loss)
                msg = _PROBE.format(mid=uuid.uuid4(), types=_TYPES[0]).encode()
                for ip in unicast:
                    for _try in range(4):
                        try:
                            usock.sendto(msg, (ip, 3702))
                            break
                        except BlockingIOError:
                            time.sleep(0.02)
                        except OSError:
                            break
                    time.sleep(0.002)
                time.sleep(0.3)
        finally:
            sweeping.clear()

    if unicast:
        sweeping.set()
        threading.Thread(target=sweep, daemon=True).start()

    found: dict[str, DiscoveredDevice] = {}
    send()
    start = time.monotonic()
    resent = False
    while True:
        left = timeout - (time.monotonic() - start)
        if sweeping.is_set():
            left = max(left, 1.0)  # keep listening until the sweep is out
        if left <= 0:
            break
        if not resent and left < timeout / 2:
            send()  # UDP is lossy: probe twice
            resent = True
        ready, _, _ = select.select(socks, [], [], min(left, 0.3))
        for s in ready:
            try:
                data, (src, _port) = s.recvfrom(65535, socket.MSG_DONTWAIT)
            except OSError:
                continue
            dev = _parse(data, src)
            if dev is None:
                continue
            key = dev.epr or src
            old = found.get(key)
            if old is None:
                found[key] = dev
                if on_found:
                    on_found(dev)
            else:
                for x in dev.xaddrs:
                    if x not in old.xaddrs:
                        old.xaddrs.append(x)
                if len(dev.scopes) > len(old.scopes):
                    old.scopes = dev.scopes
    sweeping.clear()
    for s in socks[:-1]:
        s.close()
    return sorted(found.values(), key=lambda d: tuple(int(p) if p.isdigit() else 0 for p in d.address.split(".")))
