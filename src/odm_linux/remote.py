"""Client side of odm-server: an OnvifDevice that talks to the server instead
of the camera, so odm-gui works from computers that cannot reach the cameras."""
from __future__ import annotations

import time
from urllib.parse import urlsplit

import requests

from .onvif.client import OnvifDevice, OnvifError


class ServerConnection:
    def __init__(self, url: str, token: str, timeout: float = 15.0):
        url = url.strip().rstrip("/")
        if "://" not in url:
            url = "http://" + url
        if not urlsplit(url).port:
            url += ":8790"
        self.url, self.timeout = url, timeout
        self.http = requests.Session()
        self.http.trust_env = False
        self.http.headers["Authorization"] = "Bearer " + token

    def _check(self, r: requests.Response):
        if r.status_code == 200:
            return r
        try:
            body = r.json()
        except ValueError:
            body = {}
        o = body.get("onvif") or {}
        if r.status_code == 403 and not body:
            msg = "this computer is not on the server's client list"
        elif r.status_code == 401:
            msg = "server rejected the access token"
        else:
            msg = body.get("error") or "server answered HTTP %d" % r.status_code
        raise OnvifError(msg, code=o.get("code", ""), subcodes=o.get("subcodes") or [],
                         http_status=o.get("http_status") if o else r.status_code, detail=o.get("detail", ""))

    def get(self, path: str, timeout: float | None = None, **params):
        try:
            r = self.http.get(self.url + path, params=params, timeout=timeout or self.timeout)
        except requests.RequestException as e:
            raise OnvifError("cannot reach odm-server at %s (%s)" % (self.url, type(e).__name__)) from None
        return self._check(r)

    def post(self, path: str, body: dict):
        try:
            r = self.http.post(self.url + path, json=body, timeout=self.timeout)
        except requests.RequestException as e:
            raise OnvifError("cannot reach odm-server at %s (%s)" % (self.url, type(e).__name__)) from None
        return self._check(r)

    def info(self) -> dict:
        return self.get("/api/info").json()

    def devices(self) -> list[dict]:
        return self.get("/api/devices").json()


class RemoteDevice(OnvifDevice):
    def __init__(self, conn: ServerConnection, name: str, xaddr: str):
        super().__init__(xaddr)
        self.conn, self.name = conn, name
        self.remote = True

    # credentials live on the server
    def set_credentials(self, username, password):
        pass

    def _fix_host(self, url: str) -> str:
        return url

    def device_time_offset(self, refresh: bool = False) -> float:
        if self._time_offset is None or refresh:
            self._time_offset = float(self.conn.get("/api/clock", device=self.name).json().get("offset", 0.0))
        return self._time_offset

    def services(self, refresh: bool = False) -> dict:
        if self._services is None or refresh:
            self._services = self.conn.get("/api/services", device=self.name).json()
        return self._services

    def call(self, service, op, params=None, *, xaddr=None, timeout=None, want_xml=False):
        r = self.conn.post("/api/call", {"device": self.name, "service": service, "op": op,
                                         "params": params, "xml": bool(want_xml)}).json()
        if want_xml:
            return r.get("result"), (r.get("xml") or "").encode()
        return r.get("result")

    def snapshot(self, profile_token: str) -> bytes:
        return self.conn.get("/api/snapshot", device=self.name, profile=profile_token).content

    def stream_uri(self, profile_token: str, *, protocol: str = "RTSP", stream: str = "RTP-Unicast") -> str:
        index = 0
        try:
            tokens = [p.get("@token") for p in self.profiles()]
            index = tokens.index(profile_token) if profile_token in tokens else 0
        except OnvifError:
            pass
        uri = self.conn.get("/api/stream", device=self.name, index=index).json().get("uri", "")
        if not uri:
            raise OnvifError("the server has no restream configured for this camera")
        return uri

    def authed_uri(self, uri: str) -> str:
        return uri

    def pull_point(self, *, topic_filter=None, termination="PT60S"):
        return RemotePullPoint(self)


class RemotePullPoint:
    def __init__(self, dev: RemoteDevice):
        self.dev, self.after, self.closed = dev, 0, False
        r = dev.conn.get("/api/events", device=dev.name, after=0, wait=0).json()
        self.after = r.get("seq", 0)  # only new events

    def pull(self, wait_seconds: int = 5, limit: int = 100) -> list[dict]:
        r = self.dev.conn.get("/api/events", timeout=wait_seconds + 15, device=self.dev.name,
                              after=self.after, wait=wait_seconds).json()
        self.after = r.get("seq", self.after)
        if r.get("error") and not r.get("events"):
            time.sleep(1)
        return r.get("events", [])[-limit:]

    def renew(self):
        pass

    def sync(self):
        pass

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
