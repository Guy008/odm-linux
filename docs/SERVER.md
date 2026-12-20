# odm-server: use the app from another computer

Cameras often live on a network your PC cannot reach (a separate camera VLAN,
a guest Wi-Fi, behind a firewall). `odm-server` runs on the one machine that
*can* reach them (a home server, a Raspberry Pi, your NVR box) and lets
`odm-gui` on other computers talk to the cameras through it.

- Clients never get camera passwords: the logins stay on the server.
- Only the cameras listed in the server settings can be reached; it is not an
  open proxy into the camera network.
- Only the client addresses you list may connect, and each must send the token.
- Read-only by default. Settings changes are refused until you turn
  `allow_writes` on. Configuration backup and support dumps are always refused.
- No discovery or scanning can be triggered remotely.

## Set up (on the machine that reaches the cameras)

```bash
./install.sh --no-gui        # or the full install
odm account set admin        # camera login, stored on the server only

odm-server init \
    --bind 192.168.1.10 \               # this machine's address on the PC network
    --client 192.168.1.20 \             # allowed PC (repeat, or a CIDR like 192.168.1.0/24)
    --camera door=192.168.0.50:8000 \   # NAME=HOST:PORT, repeat per camera
    --camera garden=192.168.0.51:80 \
    --stream-main 'rtsp://192.168.1.10:8554/{name}'   # optional, see "Video"

odm-server run               # try it in the foreground (Ctrl-C to stop)
odm-server token             # the token to enter in the app
```

`--bind` must be one explicit address; `0.0.0.0` is refused on purpose. The
default port is 8790 (`--port`).

Run it as a service:

```bash
mkdir -p ~/.config/systemd/user
cp packaging/odm-server.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now odm-server
loginctl enable-linger "$USER"       # keep running when you are logged out
journalctl --user -u odm-server -f   # log
```

The unit expects `odm-server` in `~/.local/bin` (where `install.sh` puts it);
edit `ExecStart` otherwise.

## On the PC

`odm-gui` > **Settings** > **ODM server**: `192.168.1.10:8790` and the token.
The device list now comes from the server.

## Video

The server does not relay video. If you already run a restreamer that the PC
can reach (go2rtc, MediaMTX, an NVR's RTSP output), give its URL template with
`--stream-main` / `--stream-sub`; `{name}` becomes the camera name. The app
then plays that instead of the camera's own stream. Edit `streams` in
`server.json` later to change it.

## server.json

`~/.config/odm-linux/server.json`, mode 600 (it holds the token):

```json
{
  "bind": "192.168.1.10",
  "port": 8790,
  "token": "(generated)",
  "clients": ["192.168.1.20"],
  "allow_writes": false,
  "cameras": [{"name": "door", "address": "192.168.0.50:8000"}],
  "streams": {"main": "rtsp://192.168.1.10:8554/{name}",
              "sub":  "rtsp://192.168.1.10:8554/{name}_sub"}
}
```

Restart after editing: `systemctl --user restart odm-server`.

## Security notes

- Traffic is plain HTTP. On an untrusted network put it behind a reverse proxy
  with TLS, or reach it through SSH/WireGuard.
- Keep `allow_writes` off unless you need to change settings remotely; every
  write is logged with the client address.
- Never publish the token. `odm-server init --force` makes a new one.

## HTTP API

All requests: `Authorization: Bearer <token>`, from an allowed client.

| Method | Path | |
|---|---|---|
| GET | `/api/info` | server version, `allow_writes` |
| GET | `/api/devices` | configured cameras |
| POST | `/api/call` | `{device, service, op, params, xml}` - any ONVIF operation (writes only when allowed) |
| GET | `/api/services?device=` | the camera's services |
| GET | `/api/clock?device=` | camera clock offset in seconds |
| GET | `/api/snapshot?device=&profile=` | `image/jpeg` |
| GET | `/api/stream?device=&profile=&index=` | restream URI (never with credentials) |
| GET | `/api/events?device=&after=&wait=` | long-poll events; one shared PullPoint per camera |
