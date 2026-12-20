# Command line (`odm`)

```
odm [-u USER] [-p PASSWORD] [-t TIMEOUT] COMMAND ...
odm --version
odm COMMAND --help
```

`HOST` is `IP`, `IP:port` or a full device service URL
(`http://IP:port/onvif/device_service`). Port 80 is assumed when missing; many
cameras use another port (8000, 8899, 2020, 6688, 10000 ...) - `odm discover`
shows it.

## Logins

Order of precedence: `-u/-p`, then `$ODM_USER` / `$ODM_PASSWORD`, then the
stored accounts.

```bash
odm account set admin                         # default login (asks for the password)
odm account set viewer --device 192.168.0.51  # login for one camera
odm account list                              # never shows passwords
odm account remove --device 192.168.0.51
```

Avoid `-p` on shared machines: the password is visible in the process list
and your shell history.

## discover

```bash
odm discover                          # multicast + the networks saved in the settings
odm discover --sweep 192.168.0.0/24   # also probe every address of this network
odm discover --sweep 192.168.0.100-120 --save   # and remember it
odm discover --sweep                  # probe all networks this computer is on
odm discover --no-sweep               # multicast only (like the Windows ODM)
odm discover --json
```

A /24 network takes a few seconds. Only probe networks you own: on networks
with intrusion detection, probing many addresses can raise alarms. To skip
addresses, add them to `sweep_exclude` in `~/.config/odm-linux/config.json`.

## Information

```bash
odm info HOST          # identification, services, network, profiles
odm profiles HOST
odm users HOST
odm time HOST          # camera clock and its offset from this computer
odm name HOST
```

## Video

```bash
odm stream-uri HOST [--profile TOKEN] [--protocol RTSP|UDP|TCP|HTTP]
odm stream-uri HOST --with-credentials   # embeds user:password - treat the output as a secret
odm snapshot HOST [--profile TOKEN] -o snap.jpg
```

## Events

```bash
odm events HOST                          # until Ctrl-C
odm events HOST --duration 60 --json
odm events HOST --filter 'tns1:RuleEngine//.'
```

## Changing settings

```bash
odm time HOST --sync                         # set the camera clock from this computer
odm time HOST --ntp pool.ntp.org             # use NTP
odm time HOST --tz CET-1CEST,M3.5.0,M10.5.0/3
odm name HOST --name "Front door" --location "Outside"
odm reboot HOST            # asks; -y to skip the question
```

## PTZ

```bash
odm ptz HOST status | position | support | presets
odm ptz HOST left|right|up|down|zoomin|zoomout [--speed 0.5] [--seconds 0.5]
odm ptz HOST stop | home
odm ptz HOST moveto 0.1,-0.3[,0.0]           # absolute position, when supported
odm ptz HOST goto PRESET_TOKEN
odm ptz HOST save "Door"                      # store a preset
odm ptz HOST remove PRESET_TOKEN
```

Some inexpensive cameras accept `AbsoluteMove` but report no real position, or
keep moving until `stop`. Try `position` before and after a move to find out.

## Any ONVIF operation

```bash
odm call HOST media GetProfiles
odm call HOST ptz GetPresets '{"ProfileToken":"PROFILE_000"}'
odm call HOST device GetNetworkInterfaces --xml
```

Services: device, media, media2, imaging, ptz, events, analytics, deviceio,
recording, search, replay, receiver (and more; see `odm call --help`).
Parameter syntax: [LIBRARY.md](LIBRARY.md#request-dictionaries).

## Menu entry

```bash
odm desktop            # add "ODM Linux" to the application menu
odm desktop --remove
```

## Exit codes

`0` ok, `1` error, `2` the camera refused the login (NotAuthorized).
