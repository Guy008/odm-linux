# Quick start

[Manual index](index.md) · [עברית](../he/quickstart.md)

Before you start: ONVIF must be enabled on the camera. Many brands ship with it
switched off, or with a separate ONVIF user - check the camera's web page or
vendor app first.

## With the desktop app

1. Open **ODM Linux** from the application menu (or run `odm-gui`).
2. Top left: type the camera's user name and password and press **Log in**.
   This login is used for every camera unless you set one per device.
3. Press **Refresh**. Cameras that answer ONVIF discovery appear in the list.
4. Missing cameras? Press **Settings**, enter your camera network
   (for example `192.168.0.0/24` or `192.168.0.100-120`), **OK**, then
   **Refresh** again. Or press **Add...** and type `IP` or `IP:port`.
5. Select a camera. Its card appears in the middle; open **Live video**.

## With the command line

```bash
odm discover                                   # multicast discovery
odm discover --sweep 192.168.0.0/24 --save     # also probe this network, and remember it
odm account set admin                          # store the login (asks for the password)
odm info 192.168.0.50:8000                     # model, firmware, services, profiles
odm snapshot 192.168.0.50:8000 -o cam.jpg      # save a picture
odm stream-uri 192.168.0.50:8000               # RTSP address (without the password)
```

The port is the camera's ONVIF port (often 80, 8000, 8080, 8899, 2020, 6688
or 10000); `odm discover` shows it in the XADDR column.

## Next

- [The desktop app](gui.md) and [Command line](cli.md) in detail.
- Your PC cannot reach the cameras? [odm-server](server.md).
- Something does not work? [Troubleshooting](troubleshooting.md).
