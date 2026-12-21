# Compatibility

[Manual index](index.md) · [עברית](../he/compatibility.md)

ODM Linux speaks standard ONVIF (SOAP over HTTP, WS-UsernameToken digest
authentication, HTTP Digest fallback). It has been **tested with a handful of
real cameras**, mostly low-cost Wi-Fi models with Happytimesoft-based ONVIF
stacks, plus a few others. It covers the **Profile S core** (discovery,
device management, media profiles, streaming, PTZ, imaging, events). Profile
T and G features are only partly covered - mostly through the generic
"call any operation" tools. Reports for other brands are welcome.

## ONVIF features

| Feature | GUI | CLI | Notes |
|---|---|---|---|
| WS-Discovery (multicast) | yes | `discover` | |
| Unicast probe of chosen networks / ranges | yes | `discover --sweep` | finds cameras that ignore multicast |
| Add device by address | yes | any `HOST` | |
| Device information, scopes, name/location | yes | `info`, `name` | |
| Services / capabilities | yes | `info` | GetServices, falls back to GetCapabilities |
| Date and time, NTP, time zone | yes | `time` | |
| Network: hostname, IPv4/DHCP, gateway, DNS, ports, zero-conf, discovery mode | yes | `call` | IPv4 only in the GUI |
| Users (list, create, modify, delete) | yes | `users` (list), `call` | |
| Reboot, soft/hard factory reset | yes | `reboot`, `call` | |
| Configuration backup / restore | yes | `call` | |
| Firmware upgrade (HTTP upload) | yes | - | not through odm-server |
| System log, support information | yes | `call` | |
| Relay outputs, digital inputs | yes | `call` | device and DeviceIO services |
| Media (Media1) profiles: list, create, delete | yes | `profiles`, `call` | |
| Video encoder configuration | yes | `call` | Media1 |
| Media2 service | explorer | `call ... media2` | no dedicated screens (Profile T partial) |
| Stream URI (RTSP/UDP/TCP/HTTP) | yes | `stream-uri` | credentials never shown unless asked |
| Snapshots (JPEG) | yes | `snapshot` | HTTP Digest or Basic, no redirects, max 16 MB |
| Live view | RTSP via Qt Multimedia, falls back to snapshots | - | |
| Imaging (brightness, contrast, saturation, sharpness, IR cut, BLC, WDR, exposure, white balance) | yes | `call` | |
| PTZ: continuous, absolute, home, presets, status | yes | `ptz` | |
| Events via PullPoint | yes | `events` | |
| Analytics modules and rules | read-only | `call` | |
| Any other operation of any listed service | ONVIF explorer | `call` | |

## Not supported

- **Recording / NVR functions**: ODM Linux does not record. Recording, search
  and replay services (Profile G) are reachable only as raw `call`s; there is
  no playback.
- **Audio**: no audio playback screen, no audio backchannel (talk to camera).
- **Analytics rule editing**, motion-zone drawing, metadata overlay.
- **Event push** (WS-BaseNotification to a local endpoint): only PullPoint.
- **Certificates / HTTPS management**, 802.1X, access policy (no screens;
  `call` only - and blocked through odm-server).
- **Receivers, action engine, door control and other Profile A/C/D/M devices**:
  no screens.
- **IPv6** configuration screens.
- **Vendor cloud / P2P apps and proprietary protocols**: only ONVIF over the
  local network. A camera with ONVIF turned off cannot be managed.
- **Multi-camera grid / wall view**: one live view at a time.

## Platforms

| Platform | Package | GUI | Verified |
|---|---|---|---|
| Debian 13+, Ubuntu 25.04+ | .deb | distribution PySide6 | Debian 13 in a container |
| Debian 12, Ubuntu 22.04 / 24.04, Mint 21/22 | .deb (CLI, server) | AppImage or pipx | packages in containers; AppImage GUI on Debian 12 |
| Fedora | .rpm | python3-pyside6 | Fedora 41 (package and AppImage GUI) |
| RHEL-likes, openSUSE | .rpm | AppImage if no PySide6 | not tested |
| Arch, Manjaro | AUR / .pkg.tar.zst | `pyside6` | Arch in a container |
| Other x86_64 Linux, glibc 2.35+ | AppImage | bundled | |
| Any Linux, Python 3.10+ | pipx / install.sh | PySide6 from PyPI | |
| Windows 10/11 x64 | installer | bundled | **experimental, CI only** |
| ARM (Raspberry Pi etc.) | .deb/.rpm/Arch (noarch), pipx | if the distribution has PySide6 | not tested; no ARM AppImage |
| macOS | - | - | not supported (pipx may work, untested) |
