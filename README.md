# ODM Linux

**English** · [עברית](README.he.md)

**A native ONVIF Device Manager for Linux.** Find the IP cameras on your
network, watch them live, and change their settings - time, network, users,
video encoder, imaging, PTZ, events - without Windows and without Wine.

ODM Linux is a Qt desktop app (`odm-gui`), a command-line tool (`odm`), an
optional LAN gateway (`odm-server`) and a small Python library. Free and open
source (MIT).

<!-- ![ODM Linux main window](docs/screenshot.png) -->

<div dir="rtl">

## בעברית

**‏ODM Linux היא תוכנה חופשית לניהול מצלמות IP בלינוקס.** היא מוצאת את המצלמות
ברשת, מציגה אותן בשידור חי ומאפשרת לשנות את ההגדרות שלהן: שעה, רשת, משתמשים,
איכות וידאו, תמונה, תנועת המצלמה (PTZ) ועוד. היא מתאימה למצלמות שתומכות בתקן ONVIF.

1. **מתקינים:** [הוראות התקנה](docs/he/install.md) ל-Debian, ‏Ubuntu, ‏Fedora, ‏Arch ול-Windows (ניסיוני).
2. **מתחילים:** [מאפס לתמונה חיה בחמש דקות](docs/he/quickstart.md).
3. **נתקעתם?** [פתרון תקלות](docs/he/troubleshooting.md) ו[שאלות נפוצות](docs/he/faq.md).

**[לדף המלא בעברית](README.he.md)** · [המדריך המלא](docs/he/index.md) · [מה נתמך ומה לא](docs/he/compatibility.md) · [אבטחה](docs/he/security.md)

</div>

## Features

- **Discovery that finds more cameras**: ONVIF multicast plus an optional direct
  probe of the networks you choose - for Wi-Fi cameras, VLANs and firewalls that
  drop multicast.
- **Live view**: RTSP through Qt Multimedia, with automatic snapshot fallback.
- **16 management screens**: identification, time/NTP, maintenance (reboot,
  factory reset, backup/restore, firmware upload), network, users, system log,
  relays, web page, events, video encoder, imaging, profiles, PTZ with presets,
  analytics (read-only).
- **ONVIF explorer** and `odm call`: send *any* ONVIF operation to any service.
- **Scriptable CLI** with JSON output, and a Python API.
- **odm-server**: use the app from a computer that cannot reach the cameras,
  without that computer ever holding camera passwords. Read-only by default.
- **Careful with secrets**: settings file is private (mode 600), passwords are
  never printed, stream URIs are shown without credentials.

## Download

From the [Releases page](https://github.com/Guy008/odm-linux/releases):

| System | File |
|---|---|
| Debian, Ubuntu, Linux Mint | `odm-linux_<ver>_all.deb` |
| Fedora, RHEL-likes, openSUSE | `odm-linux-<ver>-1.noarch.rpm` |
| Arch, Manjaro | AUR `odm-linux`, or `odm-linux-<ver>-1-any.pkg.tar.zst` |
| Any x86_64 Linux (glibc 2.35+) | `ODM_Linux-<ver>-x86_64.AppImage` |
| Windows 10/11 x64 (experimental) | `ODM_Linux-<ver>-windows-x64-setup.exe` |

## Quick install

```bash
# Debian / Ubuntu / Mint
sudo apt install ./odm-linux_<ver>_all.deb
# Fedora
sudo dnf install ./odm-linux-<ver>-1.noarch.rpm
# Arch / Manjaro
yay -S odm-linux                      # or: sudo pacman -U odm-linux-<ver>-1-any.pkg.tar.zst
sudo pacman -S pyside6                # for the GUI
# Any distribution
chmod +x ODM_Linux-<ver>-x86_64.AppImage && ./ODM_Linux-<ver>-x86_64.AppImage
# From source, per user, no sudo
git clone https://github.com/Guy008/odm-linux.git && cd odm-linux && ./install.sh
```

The `.deb` GUI uses the distribution's PySide6, available on Debian 13+ and
Ubuntu 25.04+. On Debian 12 and Ubuntu 22.04/24.04 the `.deb` gives you the
CLI and server; use the AppImage or `install.sh` for the GUI.
Details: [Installation](docs/en/install.md).

```bash
odm discover --sweep 192.168.0.0/24    # find cameras
odm account set admin                  # store the camera login
odm info 192.168.0.50:8000
odm-gui                                # or "ODM Linux" in the application menu
```

## Manual

[English manual](docs/en/index.md) · [מדריך בעברית](docs/he/index.md)

[Install](docs/en/install.md) · [Quick start](docs/en/quickstart.md) ·
[Desktop app](docs/en/gui.md) · [CLI](docs/en/cli.md) ·
[odm-server](docs/en/server.md) · [Compatibility](docs/en/compatibility.md) ·
[Security](docs/en/security.md) · [Troubleshooting](docs/en/troubleshooting.md) ·
[FAQ](docs/en/faq.md) · [Python library](docs/en/library.md)

## Supported / not supported

**Supported:** ONVIF Profile S core - WS-Discovery and unicast probing, device
management, Media1 profiles and encoder, RTSP live view and snapshots, PTZ,
imaging, PullPoint events, users, network, time/NTP, reboot/reset,
backup/restore, firmware upload, relays. Any other operation via the explorer
or `odm call`. Tested with a handful of real cameras.

**Not supported:** recording / NVR and Profile G playback, audio and audio
backchannel, analytics rule editing, event push (only PullPoint), certificate
/ HTTPS management, IPv6 configuration screens, vendor cloud / P2P apps.
Full matrix: [Compatibility](docs/en/compatibility.md).

**Platforms:** Linux x86_64 (packages verified on Debian 12/13, Ubuntu
22.04/24.04, Fedora 41, Arch). Windows: new and experimental, tested by CI only.

## Status

Beta. Reading is well tested on real cameras; settings changes are implemented
for every screen but were tried on fewer models. **Changing network settings,
users or the video encoder can disconnect recorders that use the camera** -
the app asks before those changes.

## Security

Logins are stored in plain text in a mode-600 file; `odm-server` is plain HTTP
(use it on a trusted LAN or through a VPN / SSH tunnel). See
[Security](docs/en/security.md). Report vulnerabilities privately:
[SECURITY.md](SECURITY.md).

## Support and contributing

- Questions and bugs: [GitHub Issues](https://github.com/Guy008/odm-linux/issues).
  Read [Troubleshooting](docs/en/troubleshooting.md) first and **never paste
  passwords or stream URLs with credentials**.
- Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).

## How it was made

A new, independent implementation in Python. The behaviour of the Windows
ONVIF Device Manager (its screens, and which ONVIF operations each uses) was
studied to reproduce the same feature set; no code from it is included.
Requests are built from plain Python dicts, no WSDL files.

Not affiliated with ONVIF or with the authors of the Windows ONVIF Device
Manager. "ONVIF" is a trademark of ONVIF Inc.

## License

MIT - see [LICENSE](LICENSE).
