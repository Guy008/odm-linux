# ODM Linux

**A native ONVIF Device Manager for Linux.** Find the IP cameras on your network,
watch them live, and change their settings (time, network, users, video
encoder, imaging, PTZ, events) without Windows and without Wine.

It is a desktop app (`odm-gui`), a command-line tool (`odm`) and a small Python
library, all free and open source (MIT).

- Talks standard ONVIF, so it is meant for any ONVIF camera or NVR. Tested so far
  on several low-cost Wi-Fi cameras (HiSilicon and Fullhan based); reports for
  other brands are very welcome.
- Finds cameras that ordinary ONVIF discovery misses (see below).
- Never stores passwords in plain sight: settings file is private (mode 600),
  passwords are never printed, stream URIs are shown without credentials.
- Optional **gateway server** so computers that cannot reach the camera network
  can still use the GUI, without ever holding camera passwords.

## Install

You need Linux with Python 3.10 or newer.

```bash
git clone https://github.com/OWNER/odm-linux.git
cd odm-linux
./install.sh              # app + command line, adds "ODM Linux" to the menu
./install.sh --no-gui     # command line only (much smaller)
```

No root needed: it installs for your user only (`~/.local`). It uses
[pipx](https://pipx.pypa.io) if you have it, otherwise a private virtualenv.
To remove: `./uninstall.sh` (add `--purge` to delete your settings too).

Other ways (pip, pipx straight from GitHub, distribution notes):
[docs/INSTALL.md](docs/INSTALL.md).

## Quick start

```bash
odm discover                       # find cameras
odm account set admin              # store the camera login (asks for the password)
odm info 192.168.0.50:8000         # model, firmware, services, profiles
odm snapshot 192.168.0.50:8000 -o cam.jpg
odm-gui                            # or open "ODM Linux" from the application menu
```

## The app

Left: login, device list (Refresh / Add / Settings). Middle: the device card and
its sections. Right: the selected section.

| Device            | Video channel                    |
|-------------------|----------------------------------|
| Identification    | Live video                       |
| Time settings     | Video streaming (encoder)        |
| Maintenance       | Imaging settings                 |
| Network settings  | Profiles                         |
| User management   | PTZ control                      |
| System log        | Analytics and rules (read-only)  |
| Relays            |                                  |
| Web page          |                                  |
| Events            |                                  |
| ONVIF explorer    |                                  |

The **ONVIF explorer** can call *any* ONVIF operation on any service, so
nothing a camera supports is out of reach. Full guide: [docs/GUI.md](docs/GUI.md).

## Discovery that finds more cameras

Standard ONVIF discovery is a multicast probe, and many Wi-Fi cameras, guest
networks and firewalls drop it. ODM Linux can also send the same small probe
directly to each address of a network you choose:

```bash
odm discover --sweep 192.168.0.0/24 --save    # probe this network, remember it
odm discover                                  # from now on: multicast + saved networks
```

Only the networks you list are probed (you can exclude addresses too). See
[docs/CLI.md](docs/CLI.md#discover).

## Documentation

| | |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | all install methods, upgrading, removing |
| [docs/GUI.md](docs/GUI.md) | using the desktop app |
| [docs/CLI.md](docs/CLI.md) | every `odm` command with examples |
| [docs/SERVER.md](docs/SERVER.md) | `odm-server`: use the app from another computer |
| [docs/LIBRARY.md](docs/LIBRARY.md) | using ODM Linux from Python |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | camera not found, NotAuthorized, no video... |

## Support

- Questions and bugs: [GitHub Issues](https://github.com/OWNER/odm-linux/issues).
  Please read [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) first, and
  **never paste passwords or stream URLs with credentials** in an issue.
- Security problems: see [SECURITY.md](SECURITY.md) (private report, please).
- Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).

## Status and scope

Beta. Reading everything is well tested on real cameras; settings changes are
implemented for all the screens above but have been tried on fewer camera
models. **Changing network settings, users or the video encoder can disconnect
recorders (NVR/Frigate/Blue Iris) that use the camera** - the app warns before
those changes.

Not included (compared with the Windows ODM): certificates, receivers, the
action engine, NVA analytics devices, metadata overlay and the analytics rule
editors. These operations are still reachable through the ONVIF explorer and
`odm call`.

## How it was made

ODM Linux is a new, independent implementation in Python. The behaviour of the
Windows ONVIF Device Manager (its screens, and which ONVIF operations each one
uses) was studied to reproduce the same feature set; no code from it is
included. Requests are built from plain Python dicts, no WSDL files.

Not affiliated with ONVIF or with the authors of the Windows ONVIF Device
Manager. "ONVIF" is a trademark of ONVIF Inc.

## License

MIT - see [LICENSE](LICENSE).
