# Changelog

All notable changes. Format: [Keep a Changelog](https://keepachangelog.com/), versions: [SemVer](https://semver.org/).

## [0.2.0] - unreleased

First public release.

### Added
- Desktop app `odm-gui` with 16 sections (identification, time, maintenance,
  network, users, system log, relays, web page, events, ONVIF explorer, live
  video, encoder, imaging, profiles, PTZ, analytics read-only).
- Command line `odm`: discover, info, profiles, stream-uri, snapshot, events,
  time, name, users, ptz, reboot, call, account, desktop.
- Discovery by multicast plus optional direct (unicast) probing of chosen networks.
- `odm-server`: read-only-by-default ONVIF gateway so the app can be used from
  computers that cannot reach the cameras.
- Python library (`OnvifDevice`, `discover`, PullPoint events) with dict-based requests.
- `install.sh` / `uninstall.sh`, application-menu entry and icon (`odm desktop`).
- Packages: `.deb` (Debian/Ubuntu/Mint), `.rpm` (Fedora/openSUSE), Arch package
  and AUR `PKGBUILD`, a self-contained AppImage (Python and Qt included), and
  man pages and a systemd user unit for `odm-server`.
- Windows 10/11 build (experimental): installer and portable zip, made by CI with
  PyInstaller and Inno Setup. Settings live in `%APPDATA%\odm-linux`.
- `ODM_CONFIG_DIR` environment variable to use another settings folder.

### Security
- Parameter and operation names are validated before they go into a SOAP
  request, so a caller (or an `odm-server` client) cannot inject extra XML,
  such as a write operation hidden inside a read request.
- Snapshot downloads never follow redirects (credentials stay with the camera)
  and are size-limited.
- `odm-server`: refuses bad or oversized request bodies, times out slow clients,
  limits concurrent requests, returns clean errors, and blocks reads that
  expose accounts or certificates (`GetCertificates`, `GetSystemLog`, ...).
- Settings files are always written fresh with mode 600 (a stale temporary
  file cannot keep wider permissions); the settings folder is created 700.
