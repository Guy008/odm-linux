"""odm-server - ONVIF gateway for odm-gui on other computers.

Runs on the one host that can reach the cameras. Clients never get camera
credentials and can only reach the cameras listed in the server config.

Config: ~/.config/odm-linux/server.json (mode 0600), created by `odm-server init`:
{
  "bind": "192.168.1.10", "port": 8790,
  "token": "...",                       # clients send  Authorization: Bearer <token>
  "clients": ["192.168.1.20"],          # allowed client addresses / CIDRs
  "allow_writes": false,                # Set*/Create*/Delete*/moves/reboot ...
  "cameras": [{"name": "cam1", "address": "192.168.0.50:8000"}],
  "streams": {"main": "rtsp://192.168.1.10:8554/{name}",
              "sub":  "rtsp://192.168.1.10:8554/{name}_sub"}
}
Camera credentials come from the normal odm config (odm account set ...).

API (JSON):
  GET  /api/info                                 server version, allow_writes
  GET  /api/devices                              configured cameras
  POST /api/call     {device, service, op, params, xml}
  GET  /api/services?device=
  GET  /api/clock?device=                        device clock offset (s)
  GET  /api/snapshot?device=&profile=            image/jpeg
  GET  /api/stream?device=&profile=&index=       restream URI (no credentials)
  GET  /api/events?device=&after=&wait=          long-poll; one PullPoint per camera
"""
from __future__ import annotations

import argparse
import hmac
import ipaddress
import json
import logging
import os
import secrets
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import __version__, config
from .onvif.client import SERVICES, OnvifDevice, OnvifError, normalize_xaddr

SERVER_PATH = config.PATH.with_name("server.json")
log = logging.getLogger("odm-server")

# Operations that do not change the device even though their names do not start with Get.
READ_OPS = {"CreatePullPointSubscription", "PullMessages", "Renew", "Unsubscribe", "SetSynchronizationPoint"}
# Reads that are still refused remotely (large, or expose secrets / vendor dumps).
BLOCKED_READS = {"GetSystemBackup", "GetSystemSupportInformation", "GetSystemUris", "GetSystemLog",
                 "GetPkcs10Request", "GetCertificates", "GetCACertificates",
                 "GetCertificatesStatus", "GetClientCertificateMode", "GetAccessPolicy",
                 "GetDot1XConfiguration", "GetDot1XConfigurations", "GetPasswordComplexityConfiguration"}


def is_write(op: str) -> bool:
    return not (op.startswith("Get") or op in READ_OPS)


# ---------------------------------------------------------------- config
def load_server_config(path: Path = SERVER_PATH) -> dict:
    cfg = json.loads(path.read_text())
    cfg["_path"] = str(path)
    cfg.setdefault("port", 8790)
    cfg.setdefault("clients", [])
    cfg.setdefault("allow_writes", False)
    cfg.setdefault("cameras", [])
    cfg.setdefault("streams", {})
    if not cfg.get("bind") or cfg["bind"] in ("0.0.0.0", "::", ""):
        raise SystemExit("server.json: 'bind' must be one explicit address (not 0.0.0.0)")
    if not cfg.get("token") or len(cfg["token"]) < 24:
        raise SystemExit("server.json: 'token' missing or too short (odm-server init makes one)")
    return cfg


def _write_private(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


# ---------------------------------------------------------------- devices and events
class EventHub:
    """One PullPoint per camera, shared by all clients; stops when nobody polls."""

    IDLE_STOP = 120.0

    def __init__(self, dev: OnvifDevice, name: str):
        self.dev, self.name = dev, name
        self.buf: deque = deque(maxlen=500)
        self.seq = 0
        self.cond = threading.Condition()
        self.last_poll = time.monotonic()
        self.error = ""
        self.thread: threading.Thread | None = None

    def touch(self):
        self.last_poll = time.monotonic()
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._run, daemon=True, name="events-%s" % self.name)
            self.thread.start()

    def _run(self):
        backoff = 30.0
        while time.monotonic() - self.last_poll < self.IDLE_STOP:
            try:
                with self.dev.pull_point() as pp:
                    self.error = ""
                    backoff = 30.0
                    pp.sync()
                    while time.monotonic() - self.last_poll < self.IDLE_STOP:
                        evs = pp.pull(5)
                        if evs:
                            with self.cond:
                                for ev in evs:
                                    self.seq += 1
                                    self.buf.append((self.seq, ev))
                                self.cond.notify_all()
            except OnvifError as e:
                self.error = str(e)
                log.info("events %s: %s (retry in %.0fs)", self.name, e, backoff)
                end = time.monotonic() + backoff
                while time.monotonic() < end and time.monotonic() - self.last_poll < self.IDLE_STOP:
                    time.sleep(1)
                backoff = min(backoff * 2, 300.0)
        log.info("events %s: stopped (no clients)", self.name)

    def wait(self, after: int, wait: float) -> tuple[int, list]:
        self.touch()
        end = time.monotonic() + wait
        with self.cond:
            while self.seq <= after and time.monotonic() < end:
                self.cond.wait(max(0.0, end - time.monotonic()))
            items = [ev for s, ev in self.buf if s > after]
            return self.seq, items


class Gateway:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.clients = [ipaddress.ip_network(c, strict=False) for c in cfg["clients"]]
        self.devices: dict[str, dict] = {}
        for cam in cfg["cameras"]:
            name = cam["name"]
            self.devices[name] = {"name": name, "xaddr": normalize_xaddr(cam["address"]),
                                  "stream": cam.get("stream", name)}
        self._dev: dict[str, OnvifDevice] = {}
        self._hubs: dict[str, EventHub] = {}
        self._lock = threading.RLock()  # hub() calls device() under the lock

    def client_allowed(self, addr: str) -> bool:
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            return False
        return any(ip in n for n in self.clients)

    def device(self, name: str) -> OnvifDevice:
        if name not in self.devices:
            raise KeyError(name)
        with self._lock:
            dev = self._dev.get(name)
            if dev is None:
                x = self.devices[name]["xaddr"]
                user, pw = config.account_for_xaddr(config.load(), x)
                dev = OnvifDevice(x, user, pw, timeout=8)
                self._dev[name] = dev
            return dev

    def hub(self, name: str) -> EventHub:
        with self._lock:
            h = self._hubs.get(name)
            if h is None:
                h = self._hubs[name] = EventHub(self.device(name), name)
            return h

    def stream_uri(self, name: str, index: int) -> str:
        streams = self.cfg.get("streams") or {}
        key = "main" if index == 0 else "sub"
        tpl = streams.get(key) or streams.get("main")
        return tpl.format(name=self.devices[name]["stream"]) if tpl else ""


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    gw: Gateway
    token: str
    server_version = "odm-server/" + __version__
    sys_version = ""
    timeout = 30  # seconds per socket read: slow clients cannot hold threads forever

    def log_message(self, fmt, *args):  # quiet default access log
        pass

    # -- plumbing
    def _send(self, code: int, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _err(self, code: int, msg: str, **extra):
        self._send(code, {"error": msg, **extra})

    def _guard(self) -> bool:
        ip = self.client_address[0]
        if not self.gw.client_allowed(ip):
            log.warning("refused client %s %s", ip, self.path.split("?")[0])
            self.close_connection = True
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return False
        auth = self.headers.get("Authorization", "")
        tok = auth[7:] if auth.startswith("Bearer ") else ""
        if not hmac.compare_digest(tok.encode(), self.token.encode()):
            log.warning("bad token from %s", ip)
            self._err(401, "unauthorized")
            return False
        return True

    def _query(self) -> dict:
        return {k: v[-1] for k, v in parse_qs(urlsplit(self.path).query).items()}

    def _dev(self, name: str):
        try:
            return self.gw.device(name)
        except KeyError:
            self._err(404, "unknown device")
            return None

    @staticmethod
    def _onvif_error(e: OnvifError) -> dict:
        return {"error": str(e), "onvif": {"code": e.code, "subcodes": e.subcodes,
                                           "http_status": e.http_status, "detail": e.detail[:500]}}

    # -- routes
    def do_GET(self):
        if not self._guard():
            return
        path, q = urlsplit(self.path).path, self._query()
        try:
            if path == "/api/info":
                return self._send(200, {"version": __version__, "allow_writes": bool(self.gw.cfg["allow_writes"])})
            if path == "/api/devices":
                return self._send(200, [{"name": d["name"], "xaddr": d["xaddr"]} for d in self.gw.devices.values()])
            dev = self._dev(q.get("device", ""))
            if dev is None:
                return
            if path == "/api/services":
                return self._send(200, dev.services())
            if path == "/api/clock":
                return self._send(200, {"offset": dev.device_time_offset()})
            if path == "/api/snapshot":
                return self._send(200, dev.snapshot(q.get("profile", "")), "image/jpeg")
            if path == "/api/stream":
                return self._send(200, {"uri": self.gw.stream_uri(q["device"], int(q.get("index", "0") or 0))})
            if path == "/api/events":
                after = int(q.get("after", "0") or 0)
                wait = max(0.0, min(float(q.get("wait", "5") or 5), 25.0))
                hub = self.gw.hub(q["device"])
                seq, items = hub.wait(after, wait)
                return self._send(200, {"seq": seq, "events": items, "error": hub.error})
            self._err(404, "not found")
        except OnvifError as e:
            self._send(502, self._onvif_error(e))
        except (ValueError, KeyError):
            self._err(400, "bad request")

    def do_POST(self):
        if not self._guard():
            return
        if urlsplit(self.path).path != "/api/call":
            return self._err(404, "not found")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n < 0 or n > 1024 * 1024:
                return self._err(413, "request too large")
            req = json.loads(self.rfile.read(n) or b"{}")
            name, svc, op = req["device"], req["service"], req["op"]
        except (ValueError, KeyError, TypeError):
            return self._err(400, "bad request")
        if svc not in SERVICES or not isinstance(op, str) or not op.isidentifier():
            return self._err(400, "bad service or operation")
        if op in BLOCKED_READS:
            return self._err(403, "%s is not available through the server" % op)
        write = is_write(op)
        if write and not self.gw.cfg["allow_writes"]:
            return self._err(403, "changes are switched off on the server (allow_writes)", read_only=True)
        dev = self._dev(name)
        if dev is None:
            return
        if write:
            log.warning("WRITE %s from %s: %s.%s", name, self.client_address[0], svc, op)
        params = req.get("params")
        if params is not None and not isinstance(params, dict):
            return self._err(400, "params must be an object")
        try:
            if req.get("xml"):
                parsed, raw = dev.call(svc, op, req.get("params"), want_xml=True)
                return self._send(200, {"result": parsed, "xml": raw.decode("utf-8", "replace")})
            return self._send(200, {"result": dev.call(svc, op, req.get("params"))})
        except OnvifError as e:
            if write:
                log.warning("WRITE %s from %s: %s.%s failed: %s", name, self.client_address[0], svc, op, e)
            self._send(502, self._onvif_error(e))
        except ValueError as e:
            self._send(400, {"error": str(e)})
        except Exception:
            log.exception("internal error on %s.%s", svc, op)
            self._send(500, {"error": "internal error"})


class _BoundedServer(ThreadingHTTPServer):
    """At most 16 requests at a time; more connections wait in the backlog."""
    _slots = threading.BoundedSemaphore(16)

    def process_request(self, request, client_address):
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def serve(cfg: dict) -> None:
    gw = Gateway(cfg)
    Handler.gw, Handler.token = gw, cfg["token"]
    binds = [cfg["bind"]]
    servers = []
    for b in binds:
        h = _BoundedServer((b, int(cfg["port"])), Handler)
        h.daemon_threads = True
        servers.append(h)
    log.info("odm-server %s listening on %s port %s, %d camera(s), %d client network(s), writes %s",
             __version__, "+".join(binds), cfg["port"], len(gw.devices), len(gw.clients),
             "ON" if cfg["allow_writes"] else "off")
    for h in servers[1:]:
        threading.Thread(target=h.serve_forever, kwargs={"poll_interval": 1.0}, daemon=True).start()
    try:
        servers[0].serve_forever(poll_interval=1.0)
    except KeyboardInterrupt:
        pass
    finally:
        for h in servers:
            h.server_close()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="odm-server", description="ONVIF gateway for odm-gui on other computers")
    p.add_argument("-V", "--version", action="version", version="odm-server " + __version__)
    p.add_argument("--config", type=Path, default=SERVER_PATH)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", help="write a server.json with a fresh token")
    s.add_argument("--bind", required=True, help="the one address to listen on, e.g. 192.168.1.10")
    s.add_argument("--port", type=int, default=8790)
    s.add_argument("--client", action="append", default=[], help="allowed client IP/CIDR (repeatable)")
    s.add_argument("--camera", action="append", default=[], metavar="NAME=HOST:PORT",
                   help="camera (repeatable), e.g. cam1=192.168.0.50:8000")
    s.add_argument("--stream-main", default="", help="restream URI template, e.g. rtsp://192.168.1.10:8554/{name}")
    s.add_argument("--stream-sub", default="")
    s.add_argument("--force", action="store_true")
    sub.add_parser("run", help="run the server (foreground)")
    sub.add_parser("token", help="print the client token")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)

    if a.cmd == "init":
        if a.config.exists() and not a.force:
            print("%s exists (use --force to replace)" % a.config, file=sys.stderr)
            return 1
        cams = []
        for c in a.camera:
            name, _, addr = c.partition("=")
            if not name or not addr:
                print("bad --camera %r (NAME=HOST:PORT)" % c, file=sys.stderr)
                return 1
            cams.append({"name": name, "address": addr})
        cfg = {"bind": a.bind, "port": a.port, "token": secrets.token_urlsafe(32), "clients": a.client,
               "allow_writes": False, "cameras": cams,
               "streams": {k: v for k, v in (("main", a.stream_main), ("sub", a.stream_sub)) if v}}
        _write_private(a.config, cfg)
        print("wrote %s (token: odm-server token)" % a.config)
        return 0
    cfg = load_server_config(a.config)
    if a.cmd == "token":
        print(cfg["token"])
        return 0
    serve(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
