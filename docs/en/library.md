# Python library

[Manual index](index.md) · [עברית](../he/library.md)

```bash
pip install "odm-linux @ git+https://github.com/Guy008/odm-linux.git"
```

Needs Python 3.10+ and `requests`. The GUI extra (`odm-linux[gui]`) is not needed.

```python
from odm_linux import discover, OnvifDevice, OnvifError

for d in discover(timeout=3, unicast=["192.168.0.50", "192.168.0.51"]):
    print(d.address, d.xaddr, d.name, d.hardware, d.location)

cam = OnvifDevice("192.168.0.50:8000", "admin", "secret")
print(cam.info())                       # GetDeviceInformation
profiles = cam.profiles()
token = profiles[0]["@token"]
print(cam.stream_uri(token))            # rtsp://... (no credentials)
open("snap.jpg", "wb").write(cam.snapshot(token))
```

`OnvifDevice(target, username=None, password=None, *, timeout=10.0,
rewrite_host=True, verify_tls=False)` - `target` is `IP`, `IP:port` or a
device-service URL. `rewrite_host` replaces the host in addresses the camera
returns with the one you used (useful behind NAT). Attribute
`allow_basic_auth` (default `True`) controls HTTP Basic for snapshots.

`discover(timeout=3.0, *, interfaces=None, unicast=None, ...)` returns
`DiscoveredDevice` objects (`address`, `xaddr`, `name`, `location`,
`hardware`, `to_dict()`). Helpers in `odm_linux.onvif.discovery`:
`expand_targets(["192.168.0.100-120"], exclude=[...])`, `local_networks()`.

## Calling any operation

```python
cam.call("media", "GetProfiles")
cam.device("GetNetworkInterfaces")      # shortcuts: device / media / ptz / imaging / events
cam.ptz("GetPresets", {"ProfileToken": token})
cam.ptz("ContinuousMove", {"ProfileToken": token,
                           "Velocity": {"PanTilt": {"@x": 0.5, "@y": 0}}})
cam.ptz("Stop", {"ProfileToken": token})
parsed, raw_xml = cam.call("media", "GetProfiles", want_xml=True)
```

Services: `device, media, media2, imaging, ptz, events, analytics, deviceio,
recording, search, replay, receiver`.

### Request dictionaries

- Keys are element names: `{"ProfileToken": "p0"}`.
- `"@name"` is an XML attribute: `{"PanTilt": {"@x": 0.5, "@y": 0}}`.
- `"pfx:Name"` forces a namespace prefix (`tt:`, `tds:`, `trt:` ...).
- Lists repeat the element: `{"NTPManual": [{...}, {...}]}`.

Answers come back the same way: dicts with `@attr` keys, lists for repeated
elements.

## Helpers

| | |
|---|---|
| `cam.services()` / `cam.has("ptz")` / `cam.capabilities()` | service addresses (GetServices, else GetCapabilities) |
| `cam.device_time_offset()` | camera clock minus local clock, seconds |
| `cam.system_time()`, `cam.scopes()`, `cam.name_location()`, `cam.set_name_location(n, l)` | |
| `cam.snapshot_uri(t)`, `cam.authed_uri(uri)` | `authed_uri` embeds the login - keep it secret |
| `cam.ptz_position(t)`, `cam.ptz_absolute_move(t, pan, tilt, zoom)`, `cam.ptz_wait_idle(t)`, `cam.ptz_support(t)` | |
| `cam.trace = fn(direction, url, xml_bytes)` | optional hook to see the SOAP traffic (contains the digest - do not log it publicly) |

## Events

```python
with cam.pull_point(topic_filter="tns1:RuleEngine//.") as pp:
    pp.sync()
    while True:
        for ev in pp.pull(wait_seconds=5):
            print(ev["time"], ev["topic"], ev["source"], ev["data"])
```

## Errors

Every failure raises `OnvifError` with `.code`, `.subcodes`, `.http_status`,
`.detail`, and the shortcuts `.not_authorized` and `.not_supported`.

## Authentication

WS-UsernameToken with password digest, stamped in the camera's own time (the
clock offset is measured first, so cameras with a wrong clock still accept the
login). HTTP Digest is used when the camera asks for it.
