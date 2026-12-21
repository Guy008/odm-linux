# The desktop app (`odm-gui`)

[Manual index](index.md) · [עברית](../he/gui.md)

Start it from the application menu (**ODM Linux**) or with `odm-gui`
(AppImage: run the file; Windows: Start menu).

## The window

| Column | Contents |
|---|---|
| **Left** | login (Name, Password, *Only for this device*, **Log in**), a *Search devices...* box, the device list, and the buttons **Refresh**, **Add...**, **Remove**, **Settings** |
| **Middle** | the device card (name, model, firmware, addresses, a snapshot thumbnail), the **Device** sections, a profile selector and the **Video channel** sections |
| **Right** | the open section, with its buttons and a status line |

Section buttons are greyed out when the camera does not offer the ONVIF
service they need (for example *PTZ control* without a PTZ service, or the
video-channel sections when the camera has no media profile).

### Login

- **Log in** stores the login as the *default* account, used for every camera.
- To use a different login for one camera: select it, tick **Only for this
  device**, enter its login and press **Log in**.
- Logins are saved in `config.json` (see [Security](security.md)).
- In server mode (below) these fields are disabled and show "kept on the
  server": the server holds the camera passwords.

### Device list

- **Refresh** runs discovery: an ONVIF multicast probe, plus a direct probe of
  every address in the networks configured under **Settings**, plus the
  manually added devices. The status bar tells you when only multicast was
  used.
- **Add...** adds a device by `IP`, `IP:port` or full device-service URL. It is
  remembered across restarts.
- **Remove** removes a manually added device (discovered devices simply come
  back on the next Refresh).
- The search box filters the list by text.

### Settings (Discovery settings dialog)

| Field | Meaning |
|---|---|
| Camera networks to probe | one per line: `192.168.0.0/24`, `192.168.0.100-120` or a single address. Each address gets one small UDP probe. Networks larger than 4096 addresses are refused. |
| Never probe | addresses or ranges that must never be probed (for example sensitive hosts) |
| Also probe every address of all local subnets | off by default. Leave it off on networks with intrusion detection or decoy hosts: probing every address there can raise an alarm. |
| ODM server: Server, Access token | address (`host:port`, port 8790 by default) and token of an [odm-server](server.md). Leave *Server* empty to talk to cameras directly. |

## Device sections

### Identification
Manufacturer, model, firmware, serial number, hardware ID, network
interfaces; **Name** and **Location** (ONVIF scopes) can be edited and saved.

### Time settings
Shows device time (UTC and local), this computer's time and the difference,
the current mode (manual/NTP), time zone (POSIX TZ string such as
`CET-1CEST,M3.5.0,M10.5.0/3`) and *Daylight saving time*.
- **Sync with computer now** - set the camera clock from this PC.
- **Set this time** - set a date/time manually.
- **NTP** - *Take NTP servers from DHCP* or a list of servers, then **Use NTP**.

### Maintenance
- **Reboot** (asks first).
- **Soft reset** / **Hard reset** (factory default; hard also resets the
  network). You must type `RESET` to confirm.
- **Backup...** saves the configuration files (`GetSystemBackup`) to a folder;
  **Restore...** uploads one (`RestoreSystem`).
- **Upgrade firmware...** uploads an image over HTTP (`StartFirmwareUpgrade`).
  Not available through odm-server.
- **Support information** shows the vendor diagnostic dump.

### Network settings
Host name (or from DHCP); IPv4 interface, MAC, DHCP, IP address, prefix
length, default gateway; DNS servers (or from DHCP); protocol ports (HTTP,
HTTPS, RTSP) with on/off; *Zero configuration* and *Discoverable (answers
WS-Discovery)*. Before applying, a dialog lists every change. A wrong value can
make the camera unreachable - write down the current values first.

### User management
List of camera users and roles. **Create...**, **Modify...** (leave the
password empty to keep it), **Delete**. Roles: Administrator, Operator, User,
Anonymous. Changing the password of the account you are logged in with asks
first and updates the stored login.

### System log
System or Access log (when the camera provides one); **Refresh**, **Save...**.

### Relays
Relay outputs (device or DeviceIO service) with buttons to switch their state,
and digital inputs when the camera reports them.

### Web page
The camera's own web interface address (taken from its HTTP port) and
**Open in browser**.

### Events
- *Live events*: a live table of events (motion, tampering, inputs, ...)
  received through an ONVIF PullPoint subscription; a filter box, **Stop** /
  start and **Clear**.
- *Supported topics*: the camera's event topic tree (`GetEventProperties`).

### ONVIF explorer
Pick a **Service** and an **Operation** (a list of common ones is offered; you
can type any name), enter parameters as JSON, press **Send**. The answer is
shown as a tree and as raw XML. Any operation that does not start with `Get`
asks for confirmation first, because it may change the device. Parameter
syntax: [Python library](library.md#request-dictionaries).

## Video channel sections

Pick the media profile in the selector above these buttons.

### Live video
Plays the profile's RTSP stream with Qt Multimedia. If no player is available,
the stream fails or ends, it falls back to **snapshot mode** (a new JPEG about
every 0.7 s). Also: the stream URI (shown *without* credentials) with
**Copy**, *Snapshot mode (no RTSP)*, **Save snapshot...**, **Restart**.

### Video streaming
Video encoder of the profile: encoder (codec), resolution, frame rate, bitrate
limit, encoding interval, quality, GOV length, H.264 profile, using the
values the camera offers. Applying asks first, because recorders using the
stream may disconnect.

### Imaging settings
Brightness, contrast, colour saturation, sharpness (sliders within the camera's
ranges), IR cut filter, backlight compensation, wide dynamic range, exposure
mode and white balance, when the camera supports them.

### Profiles
Lists the media profiles and their contents. **Create...** a profile by name,
**Delete** one (asks first: anything streaming it stops working).

### PTZ control
Live picture with an 8-direction pad (hold to move, release to stop), home
button, **Zoom +** / **Zoom −**, a speed slider and the current position.
Presets: **Go to** (or double-click), **Save current...**, **Remove**; plus
**Set current position as home**.

### Analytics and rules
Read-only view of analytics modules, rules, supported modules and supported
rules. Editing rules is not supported (use the explorer if you know the exact
operations).

## Server mode

When **Settings > ODM server** is filled in, the device list comes from the
server instead of discovery, the login fields are disabled, and the status bar
says "read-only" if the server does not allow changes. Some functions are not
available through the server: user list, system log, configuration backup,
support information and firmware upload. Live video uses the server's
restream address when one is configured, otherwise snapshot mode. See
[odm-server](server.md).

## Confirmations

Changes that can lock you out or break recorders always ask first: network
settings, users (including your own password), the video encoder, profile
deletion, restore, firmware, reboot, factory reset, and any non-`Get` call in
the explorer.
