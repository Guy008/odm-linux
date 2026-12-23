# Installation

[Manual index](index.md) · [עברית](../he/install.md)

Download the files from the
[Releases page](https://github.com/Guy008/odm-linux/releases). Each release also
contains `SHA256SUMS`; check a download with `sha256sum -c SHA256SUMS --ignore-missing`.

`<ver>` below is the version number, for example `0.2.0`.

## Which method should I use?

| Your system | Command line + server | Desktop app (GUI) |
|---|---|---|
| Debian 13+, Ubuntu 25.04+, Mint based on them | `.deb` | `.deb` (uses the distribution's PySide6) |
| Debian 12, Ubuntu 22.04 / 24.04, Mint 21/22 | `.deb` | AppImage, or pipx / `install.sh` |
| Fedora, RHEL-likes, openSUSE | `.rpm` | `.rpm` (Fedora ships PySide6) |
| Arch, Manjaro | AUR / `.pkg.tar.zst` | same, plus `pacman -S pyside6` |
| Any other x86_64 Linux (glibc 2.35+) | AppImage (`--cli`, `--server`) | AppImage |
| Windows 10 / 11 x64 (experimental) | installer | installer |

## Debian, Ubuntu, Linux Mint (.deb)

```bash
sudo apt install ./odm-linux_<ver>_all.deb
```

The package needs only `python3` and `python3-requests`. The GUI uses the
distribution's PySide6 packages (`python3-pyside6.qtwidgets`,
`python3-pyside6.qtmultimedia`, `python3-pyside6.qtmultimediawidgets`,
`python3-pyside6.qtsvg`), which apt installs automatically as *Recommends*
where they exist: **Debian 13 and newer, Ubuntu 25.04 and newer**.

Debian 12 and Ubuntu 22.04 / 24.04 have no PySide6 packages. There the `.deb`
gives you a working `odm` and `odm-server`; for the GUI use the
[AppImage](#appimage-any-x86_64-distribution) or [pipx](#pipx-or-installsh-from-source-per-user).
Running `odm-gui` without PySide6 prints exactly these instructions.

The package installs `/usr/bin/odm`, `/usr/bin/odm-gui`, `/usr/bin/odm-server`,
a menu entry, man pages (`man odm`, `man odm-gui`, `man odm-server`) and a
systemd user unit for the server (`/usr/lib/systemd/user/odm-server.service`).

Remove: `sudo apt remove odm-linux`.

## Fedora, RHEL-likes, openSUSE (.rpm)

```bash
sudo dnf install ./odm-linux-<ver>-1.noarch.rpm      # openSUSE: sudo zypper install ./odm-linux-<ver>-1.noarch.rpm
```

`python3-pyside6` is a weak dependency (installed when available; Fedora has it).
If your distribution has no PySide6 package, use the AppImage for the GUI.

Remove: `sudo dnf remove odm-linux`.

## Arch Linux, Manjaro

From the AUR (package `odm-linux`), with your AUR helper:

```bash
yay -S odm-linux
```

or the package file from the release:

```bash
sudo pacman -U odm-linux-<ver>-1-any.pkg.tar.zst
sudo pacman -S pyside6        # optional: needed for the GUI
```

Remove: `sudo pacman -R odm-linux`.

## AppImage (any x86_64 distribution)

One file with Python and Qt inside. Needs glibc 2.35 or newer (Ubuntu 22.04,
Debian 12, Fedora 36 and later) and the standard desktop libraries (libGL,
libEGL, libxkbcommon) that every desktop installation already has.

```bash
chmod +x ODM_Linux-<ver>-x86_64.AppImage
./ODM_Linux-<ver>-x86_64.AppImage                       # the desktop app
./ODM_Linux-<ver>-x86_64.AppImage --cli discover        # = odm discover
./ODM_Linux-<ver>-x86_64.AppImage --server run          # = odm-server run
```

Tip: an alias makes the CLI feel native:
`alias odm='~/Apps/ODM_Linux-<ver>-x86_64.AppImage --cli'`.

The AppImage does not add a menu entry by itself; use your AppImage
integration tool if you want one. Remove: delete the file.

## pipx or install.sh (from source, per user)

No root needed; everything goes to your home directory. Needs Python 3.10+.

```bash
git clone https://github.com/Guy008/odm-linux.git
cd odm-linux
./install.sh              # app + command line + menu entry
./install.sh --no-gui     # command line and server only (no PySide6, much smaller)
```

- With [pipx](https://pipx.pypa.io) installed it uses pipx; otherwise it creates
  a private virtualenv in `~/.local/share/odm-linux/venv` and links `odm`,
  `odm-gui`, `odm-server` into `~/.local/bin`.
- The GUI variant downloads PySide6 from PyPI (about 150 MB).
- Run it again to upgrade (`git pull && ./install.sh`). Settings are kept.
- `venv` missing: `sudo apt install python3-venv` (Debian/Ubuntu).
- `odm: command not found`: add `~/.local/bin` to your `PATH`.

Remove:

```bash
./uninstall.sh            # keeps your settings in ~/.config/odm-linux
./uninstall.sh --purge    # deletes them too
```

`uninstall.sh` also disables a running `odm-server` user service and removes
its unit from `~/.config/systemd/user`.

pipx without cloning:

```bash
pipx install "odm-linux[gui] @ git+https://github.com/Guy008/odm-linux.git"
odm desktop               # add the menu entry
# remove: odm desktop --remove && pipx uninstall odm-linux
```

Drop `[gui]` for the command line only.

## Windows 10 / 11 (x64) - experimental

> Windows support is new and is **tested by CI only** (build plus a smoke
> test). Please report what works and what does not.

Run `ODM_Linux-<ver>-windows-x64-setup.exe`. It installs to
`C:\Program Files\ODM Linux`, adds **ODM Linux** to the Start menu, and offers
two optional tasks: a desktop icon, and "Add odm and odm-server to PATH".
`odm.exe` and `odm-server.exe` are in the install folder.

Differences from Linux:

- Settings: `%APPDATA%\odm-linux\config.json` (and `server.json`).
- Without the Linux `ip` command, "all local subnets" discovery assumes a /24
  network around each local address. List your camera networks explicitly
  if they are larger or smaller.
- `odm desktop` is Linux only (the installer creates the Start-menu entry).
- `odm-server` has no service integration: run it in a console window, or
  create a Task Scheduler task that runs `odm-server.exe run` at log-on.
- The private-file permissions (mode 600) are a Unix concept; on Windows the
  file is protected by your user profile's normal permissions.

Remove: Settings > Apps > ODM Linux > Uninstall.

## What has been verified

- Packages install and run in containers on Debian 12 and 13, Ubuntu 22.04 and
  24.04, Fedora 41 and Arch Linux.
- The AppImage GUI starts on Debian 12 and Fedora 41.
- Windows: CI build and smoke test only.

## Where things are

| What | Linux | Windows |
|---|---|---|
| Logins, saved networks, manual devices, server link | `~/.config/odm-linux/config.json` (mode 600) | `%APPDATA%\odm-linux\config.json` |
| Server settings and token | `~/.config/odm-linux/server.json` (mode 600) | `%APPDATA%\odm-linux\server.json` |
| Menu entry (pipx / install.sh) | `~/.local/share/applications/odm-linux.desktop` | Start menu |

The environment variable `ODM_CONFIG_DIR` overrides the settings folder
(`XDG_CONFIG_HOME` is honoured too).
