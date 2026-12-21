"""odm - command line ONVIF device manager.

Credentials: -u/-p, or $ODM_USER/$ODM_PASSWORD, or the accounts saved in
~/.config/odm-linux/config.json (odm account set ...). Passwords are never printed.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
import time

from . import config
from .onvif import soap
from .onvif.client import SERVICES, OnvifDevice, OnvifError
from .onvif.discovery import discover, expand_targets, local_networks
from .onvif.soap import aslist, get


def _dev(a) -> OnvifDevice:
    cfg = config.load()
    d = OnvifDevice(a.host, timeout=a.timeout)
    user = a.user or os.environ.get("ODM_USER")
    pw = a.password or os.environ.get("ODM_PASSWORD")
    if not user:
        key = d.host
        acc = cfg.get("accounts", {})
        from urllib.parse import urlsplit
        hp = urlsplit(d.xaddr).netloc
        if hp in acc:
            user, pw = acc[hp]["username"], acc[hp]["password"]
        else:
            user, pw = config.account_for(cfg, key)
    elif pw is None:
        pw = getpass.getpass("Password for %s: " % user)
    d.set_credentials(user, pw)
    return d


def _out(obj, a=None) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def _table(rows: list[list[str]], head: list[str]) -> None:
    rows = [[str(c) for c in r] for r in rows]
    w = [max(len(h), *(len(r[i]) for r in rows)) if rows else len(h) for i, h in enumerate(head)]
    print("  ".join(h.ljust(w[i]) for i, h in enumerate(head)))
    for r in rows:
        print("  ".join(c.ljust(w[i]) for i, c in enumerate(r)))


# ------------------------------------------------------------------ commands
def cmd_discover(a):
    cfg = config.load()
    if a.no_sweep:
        targets = []
    elif a.sweep is not None:
        targets = expand_targets(a.sweep or local_networks(), cfg.get("sweep_exclude", []))
    else:
        targets = config.sweep_targets(cfg)
    if a.save and a.sweep:
        cfg["sweep_networks"] = a.sweep
        config.save(cfg)
    devs = discover(a.wait, unicast=targets or None)
    if a.json:
        return _out([d.to_dict() for d in devs])
    _table([[d.address, d.name, d.hardware, d.location, d.xaddr] for d in devs],
           ["ADDRESS", "NAME", "HARDWARE", "LOCATION", "XADDR"])
    print("\n%d device(s)" % len(devs), file=sys.stderr)


def cmd_info(a):
    d = _dev(a)
    out = {"xaddr": d.xaddr, "clock_offset_seconds": round(d.device_time_offset(), 1)}
    for key, fn in (("information", d.info),
                    ("name_location", lambda: dict(zip(("name", "location"), d.name_location()))),
                    ("services", d.services),
                    ("network_interfaces", lambda: aslist(get(d.device("GetNetworkInterfaces"), "NetworkInterfaces"))),
                    ("profiles", lambda: [{"token": p.get("@token"), "name": p.get("Name"),
                                           "encoding": get(p, "VideoEncoderConfiguration", "Encoding"),
                                           "resolution": "%sx%s" % (
                                               get(p, "VideoEncoderConfiguration", "Resolution", "Width", default="?"),
                                               get(p, "VideoEncoderConfiguration", "Resolution", "Height", default="?"))}
                                          for p in d.profiles()])):
        try:
            out[key] = fn()
        except OnvifError as e:
            out[key] = {"error": str(e)}
    _out(out)


def cmd_call(a):
    d = _dev(a)
    params = json.loads(a.params) if a.params else None
    if a.xml:
        _, raw = d.call(a.service, a.op, params, want_xml=True)
        print(soap.pretty(raw))
    else:
        _out(d.call(a.service, a.op, params))


def cmd_profiles(a):
    d = _dev(a)
    rows = []
    for p in d.profiles():
        ve = p.get("VideoEncoderConfiguration") or {}
        rows.append([p.get("@token", ""), p.get("Name", ""), ve.get("Encoding", ""),
                     "%sx%s" % (get(ve, "Resolution", "Width", default="?"), get(ve, "Resolution", "Height", default="?")),
                     get(ve, "RateControl", "FrameRateLimit", default=""),
                     get(ve, "RateControl", "BitrateLimit", default=""),
                     "yes" if p.get("PTZConfiguration") else ""])
    _table(rows, ["TOKEN", "NAME", "CODEC", "RESOLUTION", "FPS", "KBPS", "PTZ"])


def _profile(d: OnvifDevice, a) -> str:
    if a.profile:
        return a.profile
    ps = d.profiles()
    if not ps:
        raise OnvifError("device has no media profiles")
    return ps[0].get("@token", "")


def cmd_stream(a):
    d = _dev(a)
    uri = d.stream_uri(_profile(d, a), protocol=a.protocol)
    print(d.authed_uri(uri) if a.with_credentials else d._fix_host(uri))


def cmd_snapshot(a):
    d = _dev(a)
    data = d.snapshot(_profile(d, a))
    with open(a.output, "wb") as f:
        f.write(data)
    print("%s (%d bytes)" % (a.output, len(data)))


def cmd_events(a):
    d = _dev(a)
    with d.pull_point(topic_filter=a.filter) as pp:
        pp.sync()
        end = time.monotonic() + a.duration if a.duration else None
        try:
            while end is None or time.monotonic() < end:
                for ev in pp.pull(5):
                    if a.json:
                        print(json.dumps(ev, ensure_ascii=False), flush=True)
                    else:
                        kv = " ".join("%s=%s" % kv for kv in {**ev["source"], **ev["data"]}.items())
                        print("%s  %-55s %s" % (ev["time"], ev["topic"], kv), flush=True)
        except KeyboardInterrupt:
            pass


def cmd_time(a):
    d = _dev(a)
    if a.sync:
        import datetime as dt
        now = dt.datetime.now(dt.timezone.utc)
        cur = d.system_time()
        d.device("SetSystemDateAndTime", {
            "DateTimeType": "Manual", "DaylightSavings": cur.get("DaylightSavings", "false"),
            "TimeZone": {"TZ": a.tz or get(cur, "TimeZone", "TZ", default="UTC0")},
            "UTCDateTime": {"Time": {"Hour": now.hour, "Minute": now.minute, "Second": now.second},
                            "Date": {"Year": now.year, "Month": now.month, "Day": now.day}}})
        d.device_time_offset(refresh=True)
    elif a.ntp:
        d.device("SetNTP", {"FromDHCP": False, "NTPManual": [_net_host(h) for h in a.ntp]})
        cur = d.system_time()
        d.device("SetSystemDateAndTime", {"DateTimeType": "NTP",
                                          "DaylightSavings": cur.get("DaylightSavings", "false"),
                                          "TimeZone": {"TZ": a.tz or get(cur, "TimeZone", "TZ", default="UTC0")}})
    out = d.system_time()
    out["clock_offset_seconds"] = round(d.device_time_offset(refresh=True), 1)
    try:
        out["NTP"] = get(d.device("GetNTP"), "NTPInformation")
    except OnvifError:
        pass
    _out(out)


def _net_host(h: str) -> dict:
    import ipaddress
    try:
        ip = ipaddress.ip_address(h)
        return {"Type": "IPv4", "IPv4Address": h} if ip.version == 4 else {"Type": "IPv6", "IPv6Address": h}
    except ValueError:
        return {"Type": "DNS", "DNSname": h}


def cmd_name(a):
    d = _dev(a)
    if a.name is not None or a.location is not None:
        n, l = d.name_location()
        d.set_name_location(a.name if a.name is not None else n, a.location if a.location is not None else l)
    n, l = d.name_location()
    _out({"name": n, "location": l})


def cmd_users(a):
    d = _dev(a)
    _table([[u.get("Username", ""), u.get("UserLevel", "")] for u in aslist(get(d.device("GetUsers"), "User"))],
           ["USERNAME", "LEVEL"])


def cmd_ptz(a):
    d = _dev(a)
    tok = _profile(d, a)
    act = a.action
    if act == "status":
        return _out(d.ptz("GetStatus", {"ProfileToken": tok}))
    if act == "position":
        return _out(d.ptz_position(tok))
    if act == "support":
        return _out(d.ptz_support(tok))
    if act == "moveto":
        try:
            nums = [float(x) for x in (a.value or "").split(",")]
        except ValueError:
            nums = []
        if len(nums) not in (2, 3):
            raise OnvifError("moveto needs PAN,TILT or PAN,TILT,ZOOM, e.g. 0.25,-0.3,0")
        d.ptz_absolute_move(tok, nums[0], nums[1], nums[2] if len(nums) == 3 else None,
                            speed=a.speed if a.speed_set else None)
        return _out(d.ptz_wait_idle(tok))
    if act == "presets":
        ps = aslist(get(d.ptz("GetPresets", {"ProfileToken": tok}), "Preset"))
        return _table([[p.get("@token", ""), p.get("Name", "")] for p in ps], ["TOKEN", "NAME"])
    if act == "goto":
        return d.ptz("GotoPreset", {"ProfileToken": tok, "PresetToken": a.value})
    if act == "save":
        r = d.ptz("SetPreset", {"ProfileToken": tok, "PresetName": a.value})
        return _out(r)
    if act == "remove":
        return d.ptz("RemovePreset", {"ProfileToken": tok, "PresetToken": a.value})
    if act == "home":
        return d.ptz("GotoHomePosition", {"ProfileToken": tok})
    if act == "stop":
        return d.ptz("Stop", {"ProfileToken": tok, "PanTilt": True, "Zoom": True})
    a.speed = 0.5 if a.speed is None else a.speed
    vec = {"left": (-1, 0, 0), "right": (1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0),
           "zoomin": (0, 0, 1), "zoomout": (0, 0, -1)}[act]
    s = a.speed
    vel = {}
    if vec[0] or vec[1]:
        vel["PanTilt"] = {"@x": vec[0] * s, "@y": vec[1] * s}
    if vec[2]:
        vel["Zoom"] = {"@x": vec[2] * s}
    d.ptz("ContinuousMove", {"ProfileToken": tok, "Velocity": vel})
    time.sleep(a.seconds)
    d.ptz("Stop", {"ProfileToken": tok, "PanTilt": True, "Zoom": True})


def cmd_reboot(a):
    d = _dev(a)
    if not a.yes:
        if input("Reboot %s? [y/N] " % d.host).strip().lower() != "y":
            return
    _out(d.device("SystemReboot"))


def cmd_account(a):
    cfg = config.load()
    if a.action == "list":
        rows = [["(default)", cfg["default_account"].get("username", "")]]
        rows += [[h, v.get("username", "")] for h, v in sorted(cfg.get("accounts", {}).items())]
        return _table(rows, ["DEVICE", "USERNAME"])
    if a.action == "set":
        if not a.username:
            raise SystemExit("usage: odm account set USERNAME [--device HOST]")
        pw = os.environ.get("ODM_PASSWORD") or getpass.getpass("Password for %s: " % a.username)
        entry = {"username": a.username, "password": pw}
        if a.device:
            cfg.setdefault("accounts", {})[a.device] = entry
        else:
            cfg["default_account"] = entry
    elif a.action == "remove":
        if not a.device:
            raise SystemExit("usage: odm account remove --device HOST")
        cfg.get("accounts", {}).pop(a.device, None)
    config.save(cfg)
    print("saved to %s" % config.PATH)


def cmd_desktop(a):
    """Add (or remove) the application-menu entry and icon for odm-gui."""
    import os
    import shutil
    from importlib.resources import files
    if os.name == "nt":
        raise SystemExit("odm desktop is for Linux; the Windows installer adds a Start-menu entry")
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    app = data / "applications" / "odm-linux.desktop"
    icon = data / "icons/hicolor/scalable/apps/odm-linux.svg"
    if a.remove:
        for f in (app, icon):
            f.unlink(missing_ok=True)
        print("removed the menu entry")
        return
    gui = shutil.which("odm-gui") or str(Path(sys.argv[0]).resolve().with_name("odm-gui"))
    src = files("odm_linux") / "data"
    app.parent.mkdir(parents=True, exist_ok=True)
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_bytes((src / "odm-linux.svg").read_bytes())
    app.write_text((src / "odm-linux.desktop").read_text().replace("Exec=odm-gui", "Exec=%s" % gui))
    print("menu entry: %s" % app)


def main(argv=None) -> int:
    from . import __version__
    p = argparse.ArgumentParser(prog="odm", description="ONVIF Device Manager for Linux")
    p.add_argument("-V", "--version", action="version", version="odm-linux " + __version__)
    p.add_argument("-u", "--user")
    p.add_argument("-p", "--password", help="prefer $ODM_PASSWORD or 'odm account set'")
    p.add_argument("-t", "--timeout", type=float, default=10.0)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("discover", help="find ONVIF devices (multicast + unicast subnet sweep)")
    s.add_argument("-w", "--wait", type=float, default=3.0)
    s.add_argument("--sweep", nargs="*", metavar="NET", help="probe these CIDR / a.b.c.d-e ranges (no value: all local subnets). "
                        "Default: the networks saved in the configuration")
    s.add_argument("--no-sweep", action="store_true", help="multicast only, like the Windows ODM")
    s.add_argument("--save", action="store_true", help="store the --sweep networks as the default")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_discover)

    def host(name, fn, help):
        s = sub.add_parser(name, help=help)
        s.add_argument("host", help="IP, IP:port or device service URL")
        s.set_defaults(fn=fn)
        return s

    host("info", cmd_info, "identification, services, network, profiles")
    s = host("call", cmd_call, "call any ONVIF operation: odm call HOST media GetProfiles")
    s.add_argument("service", choices=sorted(SERVICES))
    s.add_argument("op")
    s.add_argument("params", nargs="?", help='JSON, e.g. \'{"ProfileToken":"p0"}\'')
    s.add_argument("--xml", action="store_true", help="print the raw XML answer")
    host("profiles", cmd_profiles, "media profiles")
    s = host("stream-uri", cmd_stream, "RTSP URI of a profile")
    s.add_argument("--profile")
    s.add_argument("--protocol", default="RTSP", choices=["RTSP", "UDP", "TCP", "HTTP"])
    s.add_argument("--with-credentials", action="store_true", help="embed user:password (secret!)")
    s = host("snapshot", cmd_snapshot, "save a JPEG snapshot")
    s.add_argument("--profile")
    s.add_argument("-o", "--output", default="snapshot.jpg")
    s = host("events", cmd_events, "print events (PullPoint)")
    s.add_argument("--filter", help="topic filter, e.g. tns1:RuleEngine//.")
    s.add_argument("--duration", type=float, default=0, help="seconds (0 = until Ctrl-C)")
    s.add_argument("--json", action="store_true")
    s = host("time", cmd_time, "show / set the device clock")
    s.add_argument("--sync", action="store_true", help="set the clock from this computer")
    s.add_argument("--ntp", nargs="+", metavar="SERVER", help="switch to NTP with these servers")
    s.add_argument("--tz", help="POSIX TZ string, e.g. CET-1CEST,M3.5.0,M10.5.0/3")
    s = host("name", cmd_name, "show / set name and location")
    s.add_argument("--name")
    s.add_argument("--location")
    host("users", cmd_users, "list users")
    s = host("ptz", cmd_ptz, "PTZ control")
    s.add_argument("action", choices=["status", "position", "support", "moveto", "left", "right", "up", "down", "zoomin", "zoomout",
                                      "stop", "home", "presets", "goto", "save", "remove"])
    s.add_argument("value", nargs="?", help="preset token (goto/remove), name (save) or PAN,TILT[,ZOOM] (moveto)")
    s.add_argument("--profile")
    s.add_argument("--speed", type=float, default=None)
    s.add_argument("--seconds", type=float, default=0.5)
    s = host("reboot", cmd_reboot, "reboot the device")
    s.add_argument("-y", "--yes", action="store_true")

    s = sub.add_parser("account", help="stored credentials")
    s.add_argument("action", choices=["list", "set", "remove"])
    s.add_argument("username", nargs="?")
    s.add_argument("--device", help="host[:port]; omit for the default account")
    s.set_defaults(fn=cmd_account)

    s = sub.add_parser("desktop", help="add the ODM Linux entry to the application menu")
    s.add_argument("--remove", action="store_true")
    s.set_defaults(fn=cmd_desktop)

    a = p.parse_args(argv)
    a.speed_set = getattr(a, "speed", None) is not None
    try:
        a.fn(a)
    except OnvifError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2 if e.not_authorized else 1
    except BrokenPipeError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
