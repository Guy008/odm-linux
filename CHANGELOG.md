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
