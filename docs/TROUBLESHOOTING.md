# Troubleshooting

## The camera is not found

1. Is the computer on the same network as the camera? `ping <camera-ip>`.
2. Multicast is often blocked (Wi-Fi cameras, guest networks, VLANs, firewalls).
   Probe the network directly: `odm discover --sweep 192.168.0.0/24`, or in the
   app add it under **Settings**.
3. ONVIF may be off on the camera. Many brands ship with it disabled: turn it on
   in the camera's web page or vendor app, and set an ONVIF user there.
4. You can always add the camera by address: `odm info IP:PORT`, or **Add** in
   the app. Common ONVIF ports: 80, 8000, 8080, 8899, 2020, 5000, 6688, 10000.
5. Your PC cannot reach the camera network at all? Use [odm-server](SERVER.md).

## NotAuthorized

- Wrong user or password. Many cameras have a separate ONVIF account, which
  is not always the same as the app or web login.
- The camera clock is far off. ODM Linux corrects for this, but some cameras
  also check their own expiry; set the time (`odm time HOST --sync`) and retry.
- Some cameras lock the account after several failed attempts; wait a few
  minutes.
- `odm` exits with code 2 in this case.

## No live video in the app

- `odm stream-uri HOST` shows the RTSP address. Try it in VLC or
  `ffplay` (add the login: `--with-credentials`, and treat that output as a secret).
- Some cameras allow only a few simultaneous streams; close other viewers.
- The app needs Qt multimedia with FFmpeg. If the video area stays black,
  check that your distribution's Qt 6 multimedia / FFmpeg packages are present.

## PTZ moves strangely

Many low-cost cameras declare `AbsoluteMove` but report position `0,0` or keep
moving until `stop`. Use short `left/right/up/down` moves (`--seconds 0.3`) and
check `odm ptz HOST position`. Presets saved in the camera are the most
reliable way back to a position.

## The app does not start

- `odm-gui` says PySide6 is missing: reinstall with the GUI (`./install.sh`).
- Qt "could not load the platform plugin xcb": install your distribution's
  `libxcb-cursor0` (Debian/Ubuntu) or `xcb-util-cursor` (Fedora/Arch).

## Reporting a problem

Open an issue with: ODM Linux version (`odm --version`), distribution, camera
brand/model/firmware (from `odm info`), the command you ran and the error.
**Remove passwords, tokens, public IP addresses and serial numbers first.**
