#!/usr/bin/env bash
# Build a self-contained AppImage (Python + Qt included) that runs on any
# x86_64 distribution with glibc 2.35+ (Ubuntu 22.04, Debian 12, Fedora 36+, ...).
# Runs inside docker/podman so the result does not depend on this machine.
#   packaging/build-appimage.sh        -> dist/packages/ODM_Linux-<version>-x86_64.AppImage
set -euo pipefail
cd "$(dirname "$0")/.."
ENGINE=$(command -v docker || command -v podman) || { echo "need docker or podman" >&2; exit 1; }
mkdir -p dist/packages
"$ENGINE" run --rm -v "$PWD:/src:ro" -v "$PWD/dist/packages:/out" -e HOST_UID="$(id -u)" ubuntu:22.04 bash -euo pipefail -c '
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip binutils file curl libgl1 libegl1 libxkbcommon0 \
  libfontconfig1 libdbus-1-3 libglib2.0-0 >/dev/null
cp -r /src /build && cd /build && rm -rf dist build
python3 -m venv /venv && . /venv/bin/activate
pip install -q --upgrade pip
pip install -q "pyinstaller>=6.10" "PySide6-Essentials>=6.6,<6.9" "PySide6-Addons>=6.6,<6.9" requests
VERSION=$(python3 -c "import re;print(re.search(r\"__version__ = .(.+?).$\", open(\"src/odm_linux/__init__.py\").read(), re.M)[1])")
pyinstaller --noconfirm --log-level WARN packaging/pyinstaller/odm.spec
APP=/build/AppDir
mkdir -p $APP/usr
cp -r dist/odm-linux $APP/usr/lib-odm
cat > $APP/AppRun <<"RUN"
#!/bin/sh
HERE=$(dirname "$(readlink -f "$0")")
case "$(basename "${ARGV0:-odm-gui}")" in
  odm|odm-*AppImage-cli) exec "$HERE/usr/lib-odm/odm" "$@";;
esac
case "${1:-}" in
  --cli) shift; exec "$HERE/usr/lib-odm/odm" "$@";;
  --server) shift; exec "$HERE/usr/lib-odm/odm-server" "$@";;
esac
exec "$HERE/usr/lib-odm/odm-gui" "$@"
RUN
chmod 755 $APP/AppRun
cp src/odm_linux/data/odm-linux.desktop $APP/odm-linux.desktop
QT_QPA_PLATFORM=offscreen python3 packaging/pyinstaller/make_icon.py src/odm_linux/data/odm-linux.svg $APP/odm-linux.png 256
curl -sSLo /tmp/appimagetool https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x /tmp/appimagetool
ARCH=x86_64 /tmp/appimagetool --appimage-extract-and-run --no-appstream $APP /out/ODM_Linux-$VERSION-x86_64.AppImage >/dev/null
chown "$HOST_UID" /out/ODM_Linux-$VERSION-x86_64.AppImage
'
ls -l dist/packages/*.AppImage
