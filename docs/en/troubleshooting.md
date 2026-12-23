# Troubleshooting

[Manual index](index.md) · [עברית](../he/troubleshooting.md)

## The camera is not found

1. Can the computer reach it? `ping 192.168.0.50`.
2. Multicast is often blocked (Wi-Fi cameras, guest networks, VLANs,
   firewalls). Probe the network directly: `odm discover --sweep 192.168.0.0/24`,
   or add it under **Settings** in the app.
3. ONVIF may be off on the camera. Many brands ship with it disabled: turn it
   on in the camera's web page or vendor app, and create an ONVIF user there.
4. Add the camera by address: `odm info IP:PORT`, or **Add...** in the app.
   Common ONVIF ports: 80, 8000, 8080, 8899, 2020, 5000, 6688, 10000.
5. A local firewall on your PC can drop the discovery answers (UDP). Allow
   incoming UDP from the camera network, or add cameras by address.
6. Your PC cannot reach the camera network at all? Use [odm-server](server.md).
7. Windows: "all local subnets" assumes /24; list the real network in Settings.

## NotAuthorized / the login is refused

- Wrong user or password. Many cameras have a separate ONVIF account that is
  not the same as the app or web login.
- The camera clock is far off. ODM Linux corrects for the offset, but some
  cameras still refuse; set the time (`odm time HOST --sync`) and retry.
- Several failed attempts can lock the account for a few minutes.
- `odm` exits with code 2 in this case; the app shows a red device card.

## No live video in the app

- `odm stream-uri HOST` shows the RTSP address. Try it in VLC or `ffplay`
  (`--with-credentials` adds the login - treat that output as a secret).
- If the status says *snapshot mode*, the RTSP player failed or is missing:
  the app needs Qt Multimedia with its FFmpeg backend. With the .deb, check that
  `python3-pyside6.qtmultimedia` and `python3-pyside6.qtmultimediawidgets` are
  installed; the AppImage and Windows builds include it.
- Some cameras allow only a few simultaneous streams; close other viewers or
  use the sub-stream profile.
- Through odm-server: video needs a restream configured (`streams`), otherwise
  only snapshots are shown.

## PTZ moves strangely

Many low-cost cameras declare `AbsoluteMove` but report position `0,0`, or keep
moving until `stop`. Use short moves (`odm ptz HOST left --seconds 0.3`) and
check `odm ptz HOST position`. Presets stored in the camera are the most
reliable way back to a position.

## The app does not start

- *"odm-gui needs Qt for Python (PySide6...)"*: install PySide6 as the message
  says (Debian 13+/Ubuntu 25.04+: the `python3-pyside6.*` packages; Fedora:
  `python3-pyside6`; Arch: `pyside6`), or use the AppImage / pipx on Debian 12
  and Ubuntu 22.04/24.04.
- AppImage: *"could not load Qt"*: install the OpenGL/EGL and xkbcommon
  libraries (Debian/Ubuntu: `libgl1 libegl1 libxkbcommon0`).
- AppImage does not run at all: it needs FUSE (`libfuse2` on many distributions),
  or run it with `--appimage-extract-and-run`. glibc must be 2.35 or newer.
- Qt *"could not load the platform plugin xcb"*: install `libxcb-cursor0`
  (Debian/Ubuntu) or `xcb-util-cursor` (Fedora/Arch).

## odm-server

- App says *"this computer is not on the server's client list"*: add the PC's
  address to `clients` in `server.json` and restart the server.
- *"server rejected the access token"*: copy it again with `odm-server token`.
- *"changes are switched off on the server (allow_writes)"*: expected - the
  server is read-only by default.
- *"... is not available through the server"*: a blocked read, see
  [server.md](server.md#security-model).
- `'bind' must be one explicit address`: use the machine's LAN address, not `0.0.0.0`.

## Reporting a problem

Open an issue at https://github.com/Guy008/odm-linux/issues with: the ODM Linux
version (`odm --version`), your distribution and install method, the camera
brand/model/firmware (from `odm info`), the command you ran and the error.
**Remove passwords, tokens, public IP addresses and serial numbers first.**
