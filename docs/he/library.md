<div dir="rtl">

# ספריית Python

[לתוכן העניינים](index.md) · [English](../en/library.md)

```bash
pip install "odm-linux @ git+https://github.com/Guy008/odm-linux.git"
```

דרושים Python 3.10 ומעלה ו-`requests`. התוספת הגרפית (`odm-linux[gui]`) לא נחוצה.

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

‏`OnvifDevice(target, username=None, password=None, *, timeout=10.0, rewrite_host=True, verify_tls=False)`
– ‏`target` הוא `IP`, ‏`IP:port` או כתובת שירות המכשיר. ‏`rewrite_host` מחליף את
המארח בכתובות שהמצלמה מחזירה במארח שבו השתמשתם (שימושי מאחורי NAT). התכונה
‏`allow_basic_auth` (ברירת מחדל `True`) קובעת אם מותר HTTP Basic בהורדת תמונות.

‏`discover(timeout=3.0, *, interfaces=None, unicast=None, ...)` מחזירה אובייקטי
‏`DiscoveredDevice` ‏(`address`, ‏`xaddr`, ‏`name`, ‏`location`, ‏`hardware`, ‏`to_dict()`).
פונקציות עזר ב-`odm_linux.onvif.discovery`: ‏`expand_targets(["192.168.0.100-120"], exclude=[...])`,
‏`local_networks()`.

## קריאה לכל פעולה

```python
cam.call("media", "GetProfiles")
cam.device("GetNetworkInterfaces")      # shortcuts: device / media / ptz / imaging / events
cam.ptz("GetPresets", {"ProfileToken": token})
cam.ptz("ContinuousMove", {"ProfileToken": token,
                           "Velocity": {"PanTilt": {"@x": 0.5, "@y": 0}}})
cam.ptz("Stop", {"ProfileToken": token})
parsed, raw_xml = cam.call("media", "GetProfiles", want_xml=True)
```

שירותים: `device, media, media2, imaging, ptz, events, analytics, deviceio,
recording, search, replay, receiver`.

### מילוני בקשה

- המפתחות הם שמות אלמנטים: `{"ProfileToken": "p0"}`.
- ‏`"@name"` הוא מאפיין XML: ‏`{"PanTilt": {"@x": 0.5, "@y": 0}}`.
- ‏`"pfx:Name"` מכריח קידומת namespace ‏(`tt:`, ‏`tds:`, ‏`trt:` ...).
- רשימה חוזרת על האלמנט: `{"NTPManual": [{...}, {...}]}`.

התשובות חוזרות באותה צורה: מילונים עם מפתחות `@attr`, ורשימות לאלמנטים שחוזרים.

## פונקציות עזר

| | |
|---|---|
| `cam.services()` / `cam.has("ptz")` / `cam.capabilities()` | כתובות השירותים (GetServices, ואם אין – GetCapabilities) |
| `cam.device_time_offset()` | שעון המצלמה פחות השעון המקומי, בשניות |
| `cam.system_time()`, `cam.scopes()`, `cam.name_location()`, `cam.set_name_location(n, l)` | |
| `cam.snapshot_uri(t)`, `cam.authed_uri(uri)` | ‏`authed_uri` מכניס את פרטי ההתחברות לכתובת – שמרו אותה בסוד |
| `cam.ptz_position(t)`, `cam.ptz_absolute_move(t, pan, tilt, zoom)`, `cam.ptz_wait_idle(t)`, `cam.ptz_support(t)` | |
| `cam.trace = fn(direction, url, xml_bytes)` | וו אופציונלי לצפייה בתעבורת SOAP (כולל את ה-digest – אל תפרסמו את היומן) |

## אירועים

```python
with cam.pull_point(topic_filter="tns1:RuleEngine//.") as pp:
    pp.sync()
    while True:
        for ev in pp.pull(wait_seconds=5):
            print(ev["time"], ev["topic"], ev["source"], ev["data"])
```

## שגיאות

כל כשל זורק `OnvifError` עם `.code`, ‏`.subcodes`, ‏`.http_status`, ‏`.detail`,
והקיצורים `.not_authorized` ו-`.not_supported`.

## אימות

‏WS-UsernameToken עם digest של הסיסמה, מוחתם בשעון של המצלמה עצמה (ההפרש נמדד
קודם, כך שגם מצלמות עם שעון שגוי מקבלות את ההתחברות). ‏HTTP Digest משמש כשהמצלמה
מבקשת אותו.

</div>
