# Installing ODM Linux

Requirements: Linux, Python 3.10+. The desktop app also needs PySide6 (Qt 6),
which the installer downloads for you (about 150 MB). For live video in the
app your system needs the usual Qt multimedia/FFmpeg libraries, which most
desktop distributions already have.

## 1. The installer (recommended)

```bash
git clone https://github.com/OWNER/odm-linux.git
cd odm-linux
./install.sh            # app + command line + menu entry
./install.sh --no-gui   # command line and server only
```

- Installs for your user only, no `sudo`.
- With [pipx](https://pipx.pypa.io) installed, it uses pipx. Otherwise it creates
  a private virtualenv in `~/.local/share/odm-linux/venv` and links
  `odm`, `odm-gui`, `odm-server` into `~/.local/bin`.
- Running it again upgrades in place. Your settings are kept.

If your distribution says `venv` is missing: `sudo apt install python3-venv`
(Debian/Ubuntu) or `sudo dnf install python3` (Fedora).
If `odm` is "command not found" afterwards, add `~/.local/bin` to your `PATH`.

## 2. pipx (no clone needed)

```bash
pipx install "odm-linux[gui] @ git+https://github.com/OWNER/odm-linux.git"
odm desktop        # add the menu entry
```

Command line only: drop `[gui]`.

## 3. pip in a virtualenv

```bash
python3 -m venv ~/odm-venv
~/odm-venv/bin/pip install "odm-linux[gui] @ git+https://github.com/OWNER/odm-linux.git"
~/odm-venv/bin/odm-gui
```

## 4. From a release file

Each GitHub release has a wheel (`odm_linux-<version>-py3-none-any.whl`):

```bash
pipx install "./odm_linux-<version>-py3-none-any.whl[gui]"
```

## Upgrading

- Installer: `git pull && ./install.sh`
- pipx: `pipx upgrade odm-linux` (or `pipx install --force ...`)

## Removing

```bash
./uninstall.sh            # keeps ~/.config/odm-linux (your logins)
./uninstall.sh --purge    # deletes them too
```

pipx users: `odm desktop --remove && pipx uninstall odm-linux`.

## Where things are

| What | Where |
|---|---|
| Logins, saved networks, manual devices | `~/.config/odm-linux/config.json` (mode 600) |
| Server settings and token | `~/.config/odm-linux/server.json` (mode 600) |
| Menu entry / icon | `~/.local/share/applications/odm-linux.desktop`, `~/.local/share/icons/hicolor/scalable/apps/odm-linux.svg` |
