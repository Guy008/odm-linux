# Using ODM Linux from Python

```bash
pip install "odm-linux @ git+https://github.com/OWNER/odm-linux.git"
```

```python
from odm_linux import discover, OnvifDevice, OnvifError

for d in discover(timeout=3, unicast=["192.168.0.50", "192.168.0.51"]):
    print(d.address, d.xaddr, d.name, d.hardware)

cam = OnvifDevice("192.168.0.50:8000", "admin", "secret")
print(cam.info())                       # GetDeviceInformation
profiles = cam.profiles()
token = profiles[0]["@token"]
print(cam.stream_uri(token))            # rtsp://... (no credentials)
open("snap.jpg", "wb").write(cam.snapshot(token))
```

## Calling any operation

```python
cam.call("media", "GetProfiles")
cam.device("GetNetworkInterfaces")      # shortcuts: device/media/ptz/imaging/events
cam.ptz("GetPresets", {"ProfileToken": token})
cam.ptz("ContinuousMove", {"ProfileToken": token,
                           "Velocity": {"PanTilt": {"@x": 0.5, "@y": 0}}})
cam.ptz("Stop", {"ProfileToken": token})
parsed, raw_xml = cam.call("media", "GetProfiles", want_xml=True)
```

Service names: `device, media, media2, imaging, ptz, events, analytics,
deviceio, recording, search, replay, receiver`.

### Request dictionaries

- Keys are element names: `{"ProfileToken": "p0"}`.
- `"@name"` is an XML attribute: `{"PanTilt": {"@x": 0.5, "@y": 0}}`.
- `"pfx:Name"` forces a namespace prefix (`tt:`, `tds:`, `trt:` ...).
- Lists repeat the element: `{"NTPManual": [{...}, {...}]}`.

Answers come back the same way: dicts, with `@attr` keys and lists for
repeated elements.

## Helpers

| | |
|---|---|
| `cam.services()` / `cam.has("ptz")` | service addresses, from GetServices or GetCapabilities |
| `cam.device_time_offset()` | camera clock minus local clock, seconds (used for authentication) |
| `cam.system_time()`, `cam.name_location()`, `cam.set_name_location(n, l)` | |
| `cam.snapshot_uri(t)`, `cam.authed_uri(uri)` | `authed_uri` embeds the login - keep it secret |
| `cam.ptz_position(t)`, `cam.ptz_absolute_move(t, pan, tilt, zoom)`, `cam.ptz_wait_idle(t)`, `cam.ptz_support(t)` | |

## Events

```python
with cam.pull_point(topic_filter="tns1:RuleEngine//.") as pp:
    while True:
        for ev in pp.pull(wait_seconds=5):
            print(ev["topic"], ev["data"])
```

## Errors

Every failure raises `OnvifError` with `.code`, `.subcodes`, `.http_status`,
`.detail`, and the shortcuts `.not_authorized` and `.not_supported`.

## Authentication

WS-UsernameToken with password digest, using the camera's own clock (the
offset is measured first, so cameras with a wrong clock still accept the
login). HTTP Digest is used when the camera asks for it.
