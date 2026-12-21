"""ONVIF client: one OnvifDevice per camera/NVT.

Session behaviour follows ODM: read the device clock without authentication,
keep the offset, sign every request with a WS-Security UsernameToken digest
stamped in *device* time, and take the service addresses from
GetServices / GetCapabilities.  HTTP Digest is used as a fallback when the
device answers 401.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import os
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit, urlunsplit

import requests
from requests.auth import HTTPDigestAuth

from . import soap
from .soap import NS, aslist, get, q

# service key -> (namespace prefix, Capabilities element name)
SERVICES = {
    "device": ("tds", "Device"),
    "media": ("trt", "Media"),
    "media2": ("tr2", None),
    "imaging": ("timg", "Imaging"),
    "ptz": ("tptz", "PTZ"),
    "events": ("tev", "Events"),
    "analytics": ("tan", "Analytics"),
    "deviceio": ("tmd", "DeviceIO"),
    "recording": ("trc", "Recording"),
    "search": ("tse", "Search"),
    "replay": ("trp", "Replay"),
    "receiver": ("trv", "Receiver"),
}

_EVENT_ACTIONS = {
    "CreatePullPointSubscription": NS["tev"] + "/EventPortType/CreatePullPointSubscriptionRequest",
    "GetEventProperties": NS["tev"] + "/EventPortType/GetEventPropertiesRequest",
    "GetServiceCapabilities": NS["tev"] + "/EventPortType/GetServiceCapabilitiesRequest",
    "PullMessages": NS["tev"] + "/PullPointSubscription/PullMessagesRequest",
    "SetSynchronizationPoint": NS["tev"] + "/PullPointSubscription/SetSynchronizationPointRequest",
    "Renew": "http://docs.oasis-open.org/wsn/bw-2/SubscriptionManager/RenewRequest",
    "Unsubscribe": "http://docs.oasis-open.org/wsn/bw-2/SubscriptionManager/UnsubscribeRequest",
}


class OnvifError(Exception):
    def __init__(self, message: str, *, code: str = "", subcodes: list[str] | None = None,
                 http_status: int | None = None, detail: str = ""):
        super().__init__(message)
        self.code = code
        self.subcodes = subcodes or []
        self.http_status = http_status
        self.detail = detail

    @property
    def not_authorized(self) -> bool:
        if self.http_status in (401, 403):
            return True
        blob = " ".join(self.subcodes + [str(self)]).lower()
        return any(k in blob for k in ("notauthorized", "not authorized", "failedauthentication",
                                       "unauthorized", "authority failure", "sender not authorized"))

    @property
    def not_supported(self) -> bool:
        blob = " ".join(self.subcodes + [str(self)]).lower()
        return any(k in blob for k in ("actionnotsupported", "not supported", "notsupported",
                                       "not implemented", "unknownaction", "no such service",
                                       "method not found", "method not implemented"))


def password_digest(nonce: bytes, created: str, password: str) -> bytes:
    """WS-Security UsernameToken profile: SHA1(nonce + created + password)."""
    return hashlib.sha1(nonce + created.encode() + password.encode()).digest()


def normalize_xaddr(target: str) -> str:
    """'192.168.0.5', '192.168.0.5:8000' or a full URL -> device service URL."""
    target = target.strip()
    if "://" not in target:
        target = "http://" + target
    u = urlsplit(target)
    path = u.path if u.path and u.path != "/" else "/onvif/device_service"
    return urlunsplit((u.scheme, u.netloc, path, u.query, ""))


class OnvifDevice:
    def __init__(self, target: str, username: str | None = None, password: str | None = None,
                 *, timeout: float = 10.0, rewrite_host: bool = True, verify_tls: bool = False):
        self.xaddr = normalize_xaddr(target)
        self.username = username or None
        self.password = password or ""
        self.timeout = timeout
        self.rewrite_host = rewrite_host
        self.http = requests.Session()
        self.http.verify = verify_tls
        # Many cameras only offer HTTP Basic for snapshots. It goes to the camera
        # itself only (redirects are never followed); set False to refuse it.
        self.allow_basic_auth = True
        self.http.trust_env = False  # cameras are LAN devices; ignore proxy env
        self._digest: HTTPDigestAuth | None = None
        self._time_offset: float | None = None  # device_utc - local_utc, seconds
        self._services: dict[str, str] | None = None
        self._caps: dict | None = None
        self._lock = threading.RLock()
        self.trace = None  # optional callable(direction, url, xml_bytes)
        if not verify_tls:
            try:
                import urllib3
                urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            except Exception:
                pass

    # ------------------------------------------------------------------ basics
    @property
    def host(self) -> str:
        return urlsplit(self.xaddr).hostname or ""

    def set_credentials(self, username: str | None, password: str | None) -> None:
        with self._lock:
            self.username = username or None
            self.password = password or ""
            self._digest = None

    def _fix_host(self, url: str) -> str:
        """Devices behind NAT / with several NICs may report an address we cannot
        reach; keep their port and path but talk to the host we already know."""
        if not url:
            return url
        if not self.rewrite_host:
            return url
        mine, theirs = urlsplit(self.xaddr), urlsplit(url)
        if not theirs.hostname or theirs.hostname == mine.hostname:
            return url
        port = theirs.port
        host = mine.hostname or ""
        if ":" in host:
            host = "[%s]" % host
        netloc = host if port is None else "%s:%d" % (host, port)
        return urlunsplit((theirs.scheme or mine.scheme, netloc, theirs.path, theirs.query, ""))

    # ------------------------------------------------------------------ clock
    def device_time_offset(self, refresh: bool = False) -> float:
        with self._lock:
            if self._time_offset is not None and not refresh:
                return self._time_offset
            self._time_offset = 0.0
            try:
                r = self._call_raw(self.xaddr, "tds", "GetSystemDateAndTime", None, secure=False)
                self._time_offset = _offset_from(r)
            except Exception:
                pass
            return self._time_offset

    def device_now(self) -> dt.datetime:
        return dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=self.device_time_offset())

    # ------------------------------------------------------------------ envelope
    def _security_header(self) -> ET.Element:
        created = self.device_now().strftime("%Y-%m-%dT%H:%M:%S.000Z")
        nonce = os.urandom(16)
        digest = password_digest(nonce, created, self.password)
        sec = ET.Element(q("wsse", "Security"))
        sec.set(q("s", "mustUnderstand"), "true")
        tok = ET.SubElement(sec, q("wsse", "UsernameToken"))
        ET.SubElement(tok, q("wsse", "Username")).text = self.username
        pw = ET.SubElement(tok, q("wsse", "Password"))
        pw.set("Type", "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest")
        pw.text = base64.b64encode(digest).decode()
        n = ET.SubElement(tok, q("wsse", "Nonce"))
        n.set("EncodingType", "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary")
        n.text = base64.b64encode(nonce).decode()
        ET.SubElement(tok, q("wsu", "Created")).text = created
        return sec

    def _envelope(self, ns_prefix: str, op: str, params, *, secure: bool, action: str,
                  to: str | None, raw_body: ET.Element | None = None) -> bytes:
        env = ET.Element(q("s", "Envelope"))
        header = ET.SubElement(env, q("s", "Header"))
        if to:
            ET.SubElement(header, q("wsa", "Action")).text = action
            ET.SubElement(header, q("wsa", "MessageID")).text = "urn:uuid:%s" % uuid.uuid4()
            rt = ET.SubElement(header, q("wsa", "ReplyTo"))
            ET.SubElement(rt, q("wsa", "Address")).text = NS["wsa"] + "/anonymous"
            ET.SubElement(header, q("wsa", "To")).text = to
        if secure and self.username:
            header.append(self._security_header())
        body = ET.SubElement(env, q("s", "Body"))
        if raw_body is not None:
            body.append(raw_body)
        else:
            req = ET.SubElement(body, q(ns_prefix, soap.check_name(op)))
            if isinstance(params, dict):
                for k, v in params.items():
                    if not isinstance(k, str):
                        raise ValueError("parameter names must be strings")
                    if k.startswith("@"):
                        req.set(soap.check_name(k[1:]), soap._scalar(v))
                    else:
                        soap.build(req, k, v, ns_prefix, 0)
        return b'<?xml version="1.0" encoding="utf-8"?>' + ET.tostring(env, encoding="utf-8")

    # ------------------------------------------------------------------ transport
    def _post(self, url: str, data: bytes, action: str, timeout: float | None) -> requests.Response:
        headers = {"Content-Type": 'application/soap+xml; charset=utf-8; action="%s"' % action}
        if self.trace:
            self.trace("request", url, data)
        t = timeout or self.timeout
        try:
            resp = self.http.post(url, data=data, headers=headers, timeout=t, auth=self._digest)
            if resp.status_code == 401 and self.username and self._digest is None \
                    and "digest" in resp.headers.get("WWW-Authenticate", "").lower():
                self._digest = HTTPDigestAuth(self.username, self.password)
                resp = self.http.post(url, data=data, headers=headers, timeout=t, auth=self._digest)
        except requests.RequestException as e:
            raise OnvifError("connection failed: %s" % _short(e)) from None
        if self.trace:
            self.trace("response", url, resp.content)
        return resp

    def _call_raw(self, url: str, ns_prefix: str, op: str, params, *, secure: bool = True,
                  action: str | None = None, addressing: bool = False,
                  timeout: float | None = None, raw_body: ET.Element | None = None,
                  want_xml: bool = False):
        action = action or "%s/%s" % (NS[ns_prefix], op)
        if secure and self.username:
            self.device_time_offset()
        data = self._envelope(ns_prefix, op, params, secure=secure, action=action,
                              to=url if addressing else None, raw_body=raw_body)
        resp = self._post(url, data, action, timeout)
        content = resp.content or b""
        root = None
        if content.strip():
            try:
                root = ET.fromstring(content)
            except ET.ParseError:
                root = None
        if root is None:
            if resp.status_code >= 400:
                raise OnvifError("HTTP %d %s" % (resp.status_code, resp.reason or ""),
                                 http_status=resp.status_code)
            if not content.strip():
                return ("", content) if want_xml else ""
            raise OnvifError("device returned a non-XML answer (HTTP %d)" % resp.status_code,
                             http_status=resp.status_code)
        body = root.find(q("s", "Body"))
        if body is None:  # SOAP 1.1 answer
            body = root.find("{http://schemas.xmlsoap.org/soap/envelope/}Body")
        if body is None:
            raise OnvifError("malformed SOAP answer", http_status=resp.status_code)
        fault = next((c for c in body if soap.local(c.tag) == "Fault"), None)
        if fault is not None:
            raise _fault(fault, resp.status_code)
        if resp.status_code >= 400:
            raise OnvifError("HTTP %d %s" % (resp.status_code, resp.reason or ""),
                             http_status=resp.status_code)
        first = next(iter(body), None)
        parsed = soap.parse(first) if first is not None else ""
        return (parsed, content) if want_xml else parsed

    # ------------------------------------------------------------------ services
    def services(self, refresh: bool = False) -> dict[str, str]:
        """service key -> XAddr."""
        with self._lock:
            if self._services is not None and not refresh:
                return self._services
            found: dict[str, str] = {"device": self.xaddr}
            ns_to_key = {NS[p]: k for k, (p, _) in SERVICES.items()}
            err = None
            try:
                r = self._call_raw(self.xaddr, "tds", "GetServices", {"IncludeCapability": False})
                for s in aslist(get(r, "Service")):
                    key = ns_to_key.get(s.get("Namespace", ""))
                    if key and s.get("XAddr"):
                        found[key] = self._fix_host(s["XAddr"])
            except OnvifError as e:
                err = e
            if len(found) <= 1:
                try:
                    caps = self.capabilities()
                    for key, (_, cap) in SERVICES.items():
                        x = get(caps, cap, "XAddr") if cap else None
                        if not x and cap:
                            x = get(caps, "Extension", cap, "XAddr")
                        if x:
                            found.setdefault(key, self._fix_host(x))
                except OnvifError as e:
                    if err is None or e.not_authorized:
                        err = e
                    if err.not_authorized:
                        raise err from None
            found["device"] = self.xaddr
            if len(found) <= 1 and err is not None:
                raise err  # unreachable or refusing: do not cache an empty service list
            self._services = found
            return found

    def capabilities(self, refresh: bool = False) -> dict:
        with self._lock:
            if self._caps is None or refresh:
                r = self._call_raw(self.xaddr, "tds", "GetCapabilities", {"Category": "All"})
                self._caps = get(r, "Capabilities", default={}) or {}
            return self._caps

    def has(self, service: str) -> bool:
        try:
            return service in self.services()
        except OnvifError:
            return False

    def call(self, service: str, op: str, params: dict | None = None, *,
             xaddr: str | None = None, timeout: float | None = None, want_xml: bool = False):
        """Invoke `op` on a service ('device', 'media', 'ptz', ...)."""
        if service not in SERVICES:
            raise OnvifError("unknown service %r" % service)
        prefix = SERVICES[service][0]
        if xaddr is None:
            if service == "device":
                xaddr = self.xaddr
            else:
                xaddr = self.services().get(service)
                if not xaddr:
                    raise OnvifError("device does not offer the %s service" % service,
                                     subcodes=["ActionNotSupported"])
        action = _EVENT_ACTIONS.get(op) if service == "events" else None
        return self._call_raw(xaddr, prefix, op, params, action=action,
                              addressing=(service == "events"), timeout=timeout, want_xml=want_xml)

    # convenience per-service shortcuts
    def device(self, op, params=None, **kw):
        return self.call("device", op, params, **kw)

    def media(self, op, params=None, **kw):
        return self.call("media", op, params, **kw)

    def ptz(self, op, params=None, **kw):
        return self.call("ptz", op, params, **kw)

    def imaging(self, op, params=None, **kw):
        return self.call("imaging", op, params, **kw)

    def events(self, op, params=None, **kw):
        return self.call("events", op, params, **kw)

    # ------------------------------------------------------------------ facade (ODM's OdmSession)
    def info(self) -> dict:
        return self.device("GetDeviceInformation") or {}

    def scopes(self) -> list[dict]:
        return aslist(get(self.device("GetScopes"), "Scopes"))

    def name_location(self) -> tuple[str, str]:
        from .discovery import scope_value
        items = [s.get("ScopeItem", "") for s in self.scopes()]
        return scope_value(items, "name"), scope_value(items, "location")

    def set_name_location(self, name: str, location: str) -> None:
        """Replace the configurable name/ and location/ scopes, keep the others."""
        from urllib.parse import quote
        base = "onvif://www.onvif.org/"
        keep = []
        for s in self.scopes():
            item = s.get("ScopeItem", "")
            if s.get("ScopeDef", "Configurable") != "Configurable":
                continue
            low = item.lower()
            if low.startswith(base + "name/") or low.startswith(base + "location/"):
                continue
            keep.append(item)
        if name:
            keep.append(base + "name/" + quote(name, safe=""))
        for part in [p for p in location.split(",") if p.strip()] if location else []:
            keep.append(base + "location/" + quote(part.strip(), safe=""))
        self.device("SetScopes", {"Scopes": keep})

    def profiles(self) -> list[dict]:
        return aslist(get(self.media("GetProfiles"), "Profiles"))

    def stream_uri(self, profile_token: str, *, protocol: str = "RTSP", stream: str = "RTP-Unicast") -> str:
        r = self.media("GetStreamUri", {
            "StreamSetup": {"Stream": stream, "Transport": {"Protocol": protocol}},
            "ProfileToken": profile_token})
        return get(r, "MediaUri", "Uri", default="") or ""

    def snapshot_uri(self, profile_token: str) -> str:
        r = self.media("GetSnapshotUri", {"ProfileToken": profile_token})
        return get(r, "MediaUri", "Uri", default="") or ""

    def snapshot(self, profile_token: str) -> bytes:
        uri = self._fix_host(self.snapshot_uri(profile_token))
        if not uri:
            raise OnvifError("device returned no snapshot URI")
        try:
            # No redirects: a device (or someone spoofing it) must not be able to
            # send this request, and the credentials answering it, to another host.
            r = self._get_capped(uri, None)
            if r[0] == 401 and self.username:
                kind = r[1].lower()
                if "digest" in kind:
                    auth = HTTPDigestAuth(self.username, self.password)
                elif uri.lower().startswith("https:") or self.allow_basic_auth:
                    auth = (self.username, self.password)
                else:
                    raise OnvifError("snapshot needs HTTP Basic authentication over plain HTTP; "
                                     "refused so the password is not sent in clear text", http_status=401)
                r = self._get_capped(uri, auth)
        except requests.RequestException as e:
            raise OnvifError("snapshot download failed: %s" % _short(e)) from None
        if r[0] != 200:
            raise OnvifError("snapshot download failed: HTTP %d" % r[0], http_status=r[0])
        return r[2]

    MAX_SNAPSHOT = 16 * 1024 * 1024

    def _get_capped(self, uri: str, auth) -> tuple[int, str, bytes]:
        with self.http.get(uri, timeout=self.timeout, auth=auth, allow_redirects=False, stream=True) as r:
            buf = bytearray()
            if r.status_code == 200:
                for chunk in r.iter_content(65536):
                    buf += chunk
                    if len(buf) > self.MAX_SNAPSHOT:
                        raise OnvifError("snapshot larger than %d MB" % (self.MAX_SNAPSHOT >> 20))
            return r.status_code, r.headers.get("WWW-Authenticate", ""), bytes(buf)

    def authed_uri(self, uri: str) -> str:
        """RTSP/HTTP URI with credentials embedded (for handing to a player).
        Contains the password - never log it."""
        from urllib.parse import quote
        if not uri or not self.username:
            return self._fix_host(uri)
        u = urlsplit(self._fix_host(uri))
        if u.username:
            return urlunsplit(u)
        host = u.hostname or ""
        if ":" in host:
            host = "[%s]" % host
        netloc = "%s:%s@%s" % (quote(self.username, safe=""), quote(self.password, safe=""), host)
        if u.port:
            netloc += ":%d" % u.port
        return urlunsplit((u.scheme, netloc, u.path, u.query, u.fragment))

    def system_time(self) -> dict:
        return get(self.device("GetSystemDateAndTime"), "SystemDateAndTime", default={}) or {}

    # ------------------------------------------------------------------ PTZ positions
    # Named positions are kept outside the camera (e.g. in Home Assistant);
    # the camera only reports where it is and moves to given coordinates.
    def ptz_position(self, profile_token: str) -> dict:
        """{'pan', 'tilt', 'zoom' (float or None), 'moving' (bool), 'utc'}."""
        st = get(self.ptz("GetStatus", {"ProfileToken": profile_token}), "PTZStatus", default={}) or {}
        pt = get(st, "Position", "PanTilt", default={}) or {}
        z = get(st, "Position", "Zoom", default={}) or {}

        def f(v):
            try:
                return float(v)
            except (TypeError, ValueError):
                return None

        ms = st.get("MoveStatus") or {}
        moving = any(soap.text_of(ms.get(k)).upper() == "MOVING" for k in ("PanTilt", "Zoom")) \
            if isinstance(ms, dict) else soap.text_of(ms).upper() == "MOVING"
        return {"pan": f(pt.get("@x")), "tilt": f(pt.get("@y")), "zoom": f(z.get("@x")),
                "moving": moving, "utc": soap.text_of(st.get("UtcTime"))}

    def ptz_absolute_move(self, profile_token: str, pan: float | None = None, tilt: float | None = None,
                          zoom: float | None = None, speed: float | None = None) -> None:
        """Move to absolute coordinates (generic space: pan/tilt -1..1, zoom 0..1).
        pan and tilt go together; give both or neither."""
        if (pan is None) != (tilt is None):
            raise OnvifError("give both pan and tilt, or neither")
        pos: dict = {}
        if pan is not None:
            pos["PanTilt"] = {"@x": max(-1.0, min(1.0, pan)), "@y": max(-1.0, min(1.0, tilt))}
        if zoom is not None:
            pos["Zoom"] = {"@x": max(0.0, min(1.0, zoom))}
        if not pos:
            raise OnvifError("nothing to move to")
        params = {"ProfileToken": profile_token, "Position": pos}
        if speed is not None:
            sp: dict = {}
            if "PanTilt" in pos:
                sp["PanTilt"] = {"@x": speed, "@y": speed}
            if "Zoom" in pos:
                sp["Zoom"] = {"@x": speed}
            params["Speed"] = sp
        self.ptz("AbsoluteMove", params)

    def ptz_wait_idle(self, profile_token: str, timeout: float = 15.0, poll: float = 0.5) -> dict:
        """Poll GetStatus until the camera stops moving; returns the final position."""
        end = time.monotonic() + timeout
        time.sleep(poll)
        pos = self.ptz_position(profile_token)
        while pos["moving"] and time.monotonic() < end:
            time.sleep(poll)
            pos = self.ptz_position(profile_token)
        return pos

    def ptz_support(self, profile_token: str) -> dict:
        """What the PTZ node of this profile declares (read-only)."""
        prof = get(self.media("GetProfile", {"ProfileToken": profile_token}), "Profile", default={}) or {}
        node_tok = get(prof, "PTZConfiguration", "NodeToken", default="")
        out = {"has_ptz_configuration": bool(prof.get("PTZConfiguration")), "node": node_tok,
               "absolute_pan_tilt": False, "absolute_zoom": False, "continuous": False, "relative": False,
               "home_supported": None, "spaces": []}
        if not node_tok:
            return out
        node = get(self.ptz("GetNode", {"NodeToken": node_tok}), "PTZNode", default={}) or {}
        sp = node.get("SupportedPTZSpaces") or {}
        out["spaces"] = [k for k in sp if not k.startswith("@")]
        out["absolute_pan_tilt"] = "AbsolutePanTiltPositionSpace" in sp
        out["absolute_zoom"] = "AbsoluteZoomPositionSpace" in sp
        out["continuous"] = "ContinuousPanTiltVelocitySpace" in sp
        out["relative"] = "RelativePanTiltTranslationSpace" in sp
        out["home_supported"] = soap.as_bool(node.get("HomeSupported")) if "HomeSupported" in node else None
        return out

    # ------------------------------------------------------------------ events
    def pull_point(self, *, topic_filter: str | None = None, termination: str = "PT60S") -> "PullPoint":
        return PullPoint(self, topic_filter=topic_filter, termination=termination)


class PullPoint:
    """PullPoint subscription (ODM 'TRY_PULL' mode)."""

    def __init__(self, dev: OnvifDevice, *, topic_filter: str | None, termination: str):
        self.dev = dev
        self.termination = termination
        params: dict = {}
        if topic_filter:
            params["Filter"] = {"wsnt:TopicExpression": {
                "@Dialect": "http://www.onvif.org/ver10/tev/topicExpression/ConcreteSet",
                "#text": topic_filter}}
        params["InitialTerminationTime"] = termination
        r = dev.events("CreatePullPointSubscription", params)
        addr = soap.text_of(get(r, "SubscriptionReference", "Address"))
        if not addr:
            raise OnvifError("device returned no subscription address")
        self.address = dev._fix_host(addr)
        self._last_renew = time.monotonic()
        self.closed = False

    def _sub(self, ns: str, op: str, params, timeout=None):
        return self.dev._call_raw(self.address, ns, op, params, action=_EVENT_ACTIONS.get(op),
                                  addressing=True, timeout=timeout)

    def pull(self, wait_seconds: int = 5, limit: int = 100) -> list[dict]:
        """Long-poll; returns a list of parsed notifications (see parse_notification)."""
        r = self._sub("tev", "PullMessages",
                      {"Timeout": "PT%dS" % wait_seconds, "MessageLimit": limit},
                      timeout=wait_seconds + self.dev.timeout)
        if time.monotonic() - self._last_renew > 20:
            self.renew()
        return [parse_notification(n) for n in aslist(get(r, "NotificationMessage"))]

    def renew(self) -> None:
        self._last_renew = time.monotonic()
        try:
            self._sub("wsnt", "Renew", {"wsnt:TerminationTime": self.termination})
        except OnvifError:
            pass  # many devices extend the subscription on every PullMessages instead

    def sync(self) -> None:
        """Ask the device to re-send the current state of all properties."""
        try:
            self._sub("tev", "SetSynchronizationPoint", None)
        except OnvifError:
            pass

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            self._sub("wsnt", "Unsubscribe", None, timeout=3)
        except OnvifError:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def parse_notification(n: dict) -> dict:
    """NotificationMessage -> {topic, time, operation, source{}, key{}, data{}}."""
    msg = get(n, "Message", "Message", default={}) or {}
    if not isinstance(msg, dict):
        msg = {}

    def items(section):
        out = {}
        sec = msg.get(section)
        if isinstance(sec, dict):
            for it in aslist(sec.get("SimpleItem")):
                if isinstance(it, dict):
                    out[it.get("@Name", "")] = it.get("@Value", "")
            for it in aslist(sec.get("ElementItem")):
                if isinstance(it, dict):
                    out[it.get("@Name", "")] = {k: v for k, v in it.items() if not k.startswith("@")}
        return out

    return {
        "topic": soap.text_of(n.get("Topic")),
        "time": msg.get("@UtcTime", ""),
        "operation": msg.get("@PropertyOperation", ""),
        "source": items("Source"),
        "key": items("Key"),
        "data": items("Data"),
    }


# ---------------------------------------------------------------------- helpers
def _short(e: Exception) -> str:
    """Exception text without URLs (they may carry credentials)."""
    name = type(e).__name__
    s = str(e)
    for marker in ("Connection refused", "timed out", "Name or service not known",
                   "No route to host", "Network is unreachable", "Connection reset",
                   "CERTIFICATE_VERIFY_FAILED", "RemoteDisconnected"):
        if marker.lower() in s.lower():
            return marker.lower()
    return name


def _offset_from(resp: dict) -> float:
    sdt = get(resp, "SystemDateAndTime", default={}) or {}
    utc = sdt.get("UTCDateTime")
    if not isinstance(utc, dict):
        return 0.0
    try:
        d, t = utc["Date"], utc["Time"]
        dev = dt.datetime(int(d["Year"]), int(d["Month"]), int(d["Day"]),
                          int(t["Hour"]), int(t["Minute"]), int(t["Second"]), tzinfo=dt.timezone.utc)
    except (KeyError, ValueError, TypeError):
        return 0.0
    return (dev - dt.datetime.now(dt.timezone.utc)).total_seconds()


def _fault(fault: ET.Element, status: int) -> OnvifError:
    code, subs, reason, detail = "", [], "", ""
    for el in fault.iter():
        name = soap.local(el.tag)
        txt = (el.text or "").strip()
        if name == "Value" and txt:
            v = txt.split(":")[-1]
            if not code:
                code = v
            else:
                subs.append(v)
        elif name in ("Text", "faultstring") and txt and not reason:
            reason = txt
        elif name == "faultcode" and txt and not code:
            code = txt.split(":")[-1]
        elif name in ("Detail", "detail"):
            detail = " ".join(t.strip() for t in el.itertext() if t.strip())
    msg = reason or "/".join(subs) or code or "SOAP fault"
    if subs and reason and not any(s.lower() in reason.lower().replace(" ", "") for s in subs):
        msg = "%s (%s)" % (reason, "/".join(subs))
    return OnvifError(msg, code=code, subcodes=subs, http_status=status, detail=detail)
