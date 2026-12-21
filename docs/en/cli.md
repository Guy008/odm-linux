# Command line (`odm`)

[Manual index](index.md) · [עברית](../he/cli.md)

```
odm [-u USER] [-p PASSWORD] [-t TIMEOUT] COMMAND ...
odm -V | --version
odm COMMAND --help
```

AppImage: `./ODM_Linux-<ver>-x86_64.AppImage --cli COMMAND ...`.
Also available as a man page: `man odm` (packages).

## Global options

| Option | Meaning |
|---|---|
| `-u USER`, `--user USER` | camera user name; asks for the password if `-p` is not given |
| `-p PASSWORD`, `--password PASSWORD` | camera password. Avoid it: it is visible in the process list and shell history. Prefer `$ODM_PASSWORD` or `odm account set` |
| `-t SECONDS`, `--timeout SECONDS` | network timeout per request (default 10) |

**HOST** is `IP`, `IP:port` or a full device-service URL
(`http://IP:port/onvif/device_service`). Port 80 is assumed when missing.

**Which login is used:** `-u`/`-p`, then `$ODM_USER` / `$ODM_PASSWORD`, then the
account stored for `IP:port`, then for `IP`, then the default account.

## Exit codes

`0` success, `1` error, `2` the camera refused the login (NotAuthorized).

---

## discover

Find ONVIF devices: multicast WS-Discovery, plus a direct (unicast) probe of
chosen networks.

| Option | Meaning |
|---|---|
| `-w SECONDS`, `--wait SECONDS` | how long to listen for answers (default 3) |
| `--sweep [NET ...]` | also probe these networks (`a.b.c.d/nn` CIDR, `a.b.c.d-e` range, or one address). With no value: every local subnet |
| `--no-sweep` | multicast only (like the Windows ODM) |
| `--save` | store the `--sweep` networks as the default for later runs and for the app |
| `--json` | JSON output |

Without `--sweep`/`--no-sweep`, the networks saved in the settings
(`sweep_networks`, and all local subnets if `sweep_local_subnets` is true) are
probed. Addresses in `sweep_exclude` are never probed. Networks above 4096
addresses are refused.

```bash
odm discover
odm discover --sweep 192.168.0.0/24
odm discover --sweep 192.168.0.100-120 --save
odm discover --sweep            # all local subnets
odm discover --no-sweep --json
```

Output columns: ADDRESS, NAME, HARDWARE, LOCATION, XADDR. Only probe networks you
own: on networks with intrusion detection, probing many addresses can raise
alarms.

## info

```bash
odm info HOST
```

JSON with the device service URL, clock offset, device information, name and
location, service addresses, network interfaces and a summary of each profile.
A part the camera refuses shows as `{"error": ...}` instead of stopping.

## profiles

```bash
odm profiles HOST
```

Table: TOKEN, NAME, CODEC, RESOLUTION, FPS, KBPS, PTZ.

## stream-uri

```bash
odm stream-uri HOST [--profile TOKEN] [--protocol RTSP|UDP|TCP|HTTP] [--with-credentials]
```

Prints the stream address of a profile (default: the first). The address is
printed **without** the password unless `--with-credentials` is given - then
treat the output as a secret.

## snapshot

```bash
odm snapshot HOST [--profile TOKEN] [-o FILE]     # default file: snapshot.jpg
```

## events

```bash
odm events HOST [--filter TOPIC] [--duration SECONDS] [--json]
odm events HOST                              # until Ctrl-C
odm events HOST --duration 60 --json         # one JSON object per line
odm events HOST --filter 'tns1:RuleEngine//.'
```

Uses an ONVIF PullPoint subscription.

## time

```bash
odm time HOST                                # show the clock, offset and NTP settings
odm time HOST --sync                         # set the camera clock from this computer
odm time HOST --ntp pool.ntp.org 10.1.2.1    # switch to NTP with these servers
odm time HOST --sync --tz CET-1CEST,M3.5.0,M10.5.0/3
```

`--tz` takes a POSIX TZ string and is applied together with `--sync` or `--ntp`.

## name

```bash
odm name HOST                                     # show
odm name HOST --name "Front door" --location "Outside"
```

## users

```bash
odm users HOST            # USERNAME, LEVEL (passwords are never shown)
```

## ptz

```bash
odm ptz HOST ACTION [VALUE] [--profile TOKEN] [--speed S] [--seconds T]
```

| Action | |
|---|---|
| `status`, `position`, `support` | PTZ status, current position, what the camera supports |
| `left`, `right`, `up`, `down`, `zoomin`, `zoomout` | continuous move for `--seconds` (default 0.5) at `--speed` (default 0.5), then stop |
| `stop`, `home` | stop; go to the home position |
| `moveto PAN,TILT[,ZOOM]` | absolute move (when supported), waits until idle; `--speed` optional |
| `presets`, `goto TOKEN`, `save NAME`, `remove TOKEN` | list / go to / store / delete presets |

```bash
odm ptz HOST left --seconds 0.3
odm ptz HOST moveto 0.1,-0.3,0
odm ptz HOST save "Door"
```

Some inexpensive cameras accept `AbsoluteMove` but report no real position, or
keep moving until `stop`. Check with `position` before and after.

## reboot

```bash
odm reboot HOST          # asks first
odm reboot HOST -y       # no question
```

## call - any ONVIF operation

```bash
odm call HOST SERVICE OPERATION ['JSON-PARAMS'] [--xml]
odm call HOST media GetProfiles
odm call HOST ptz GetPresets '{"ProfileToken":"PROFILE_000"}'
odm call HOST device GetNetworkInterfaces --xml     # raw XML answer
```

Services: `analytics`, `device`, `deviceio`, `events`, `imaging`, `media`,
`media2`, `ptz`, `receiver`, `recording`, `replay`, `search`.
Parameter syntax: [library.md](library.md#request-dictionaries). `call` does not
ask for confirmation - be careful with `Set*`, `Create*`, `Delete*`.

## account - stored logins

```bash
odm account set admin                          # default login (asks for the password)
odm account set viewer --device 192.168.0.51   # login for one camera (host or host:port)
odm account list                               # DEVICE, USERNAME - never passwords
odm account remove --device 192.168.0.51
```

`account set` reads the password from `$ODM_PASSWORD` if set, otherwise asks.

## desktop - menu entry (Linux)

```bash
odm desktop             # add "ODM Linux" to the application menu (for pipx installs)
odm desktop --remove
```

Not needed with the .deb/.rpm/Arch packages, which install the menu entry.

## Environment

| Variable | |
|---|---|
| `ODM_USER`, `ODM_PASSWORD` | login used when `-u`/`-p` are not given |
| `ODM_CONFIG_DIR` | settings folder instead of `~/.config/odm-linux` |
