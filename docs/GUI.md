# The desktop app (`odm-gui`)

Open **ODM Linux** from the application menu, or run `odm-gui`.

## Layout

- **Left:** the login used for cameras, a search box, and the device list with
  **Refresh** (discovery), **Add** / **Remove** (cameras by address) and **Settings**.
- **Middle:** the selected device: name, model, firmware, addresses, and the
  list of sections.
- **Right:** the open section.

## First steps

1. Enter the camera username and password at the top left and press
   **Log in**. This is the *default* login, used for every camera. For a camera
   with a different login: select it, tick **Only for this device**, enter its
   login and press **Log in**.
2. Press **Refresh**. If some cameras are missing, open **Settings** and add
   the camera network (for example `192.168.0.0/24` or `192.168.0.100-120`);
   ODM Linux then probes those addresses one by one as well. You can also
   **Add** a camera by `IP` or `IP:port`.
3. Select a camera and open a section.

A red card means the camera did not answer (wrong address/port, powered off) or
refused the login (`NotAuthorized`): see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Sections

**Device**
- *Identification* - manufacturer, model, firmware, serial, hardware ID; name and location.
- *Time settings* - camera clock vs. this computer, sync it, NTP, time zone.
- *Maintenance* - reboot, backup/restore configuration, firmware upload, support info.
- *Network settings* - IP/DHCP, DNS, NTP, gateway, ports, discovery mode.
- *User management* - list, add, modify, delete camera users.
- *System log*, *Relays* (relay outputs), *Web page* (opens the camera's own page).
- *Events* - live events (motion, tampering, inputs) through a PullPoint subscription.
- *ONVIF explorer* - every service and operation the camera offers; fill the
  request as JSON and call it. Anything not starting with `Get` asks first.

**Video channel** (per media profile)
- *Live video* - the RTSP stream of the profile.
- *Video streaming* - encoder: codec, resolution, frame rate, bitrate, GOP, quality.
- *Imaging settings* - brightness, contrast, saturation, sharpness, IR cut, WDR, backlight.
- *Profiles* - create, inspect, delete media profiles.
- *PTZ control* - move, zoom, presets, home position, absolute position when supported.
- *Analytics and rules* - read-only view of analytics modules and rules.

## Safety

Changes that can lock you out or break recorders ask for confirmation first:
network settings, users (including your own password), the video encoder,
profile deletion, restore, firmware, reboot. Write down the current values
before changing the network setup of a camera you cannot reach physically.

## Using the app from another computer

If your PC cannot reach the cameras (separate camera network, VLAN, guest Wi-Fi),
run `odm-server` on a machine that can, and enter its address and token under
**Settings > ODM server**. The device list then comes from the server and the
PC never holds camera passwords. See [SERVER.md](SERVER.md).
