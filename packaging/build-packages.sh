#!/usr/bin/env bash
# Build the Linux distribution packages: .deb (Debian/Ubuntu/Mint),
# .rpm (Fedora/RHEL/openSUSE) and .pkg.tar.zst (Arch/Manjaro).
# Needs docker (or podman) for nfpm, or nfpm itself on PATH.
#   packaging/build-packages.sh            -> dist/packages/
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
VERSION=$(python3 -c 'import re;print(re.search(r"__version__ = \"(.+?)\"", open("src/odm_linux/__init__.py").read())[1])')
OUT=$ROOT/dist/packages
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
S=$WORK/stage

install -d "$S/usr/bin" "$S/usr/lib/odm-linux" "$S/usr/share/applications" \
  "$S/usr/share/icons/hicolor/scalable/apps" "$S/usr/share/doc/odm-linux" \
  "$S/usr/share/licenses/odm-linux" "$S/usr/share/man/man1" "$S/usr/lib/systemd/user"
cp -r src/odm_linux "$S/usr/lib/odm-linux/"
find "$S/usr/lib/odm-linux" -name __pycache__ -prune -exec rm -rf {} +
for pair in odm:cli odm-server:server odm-gui:gui.app; do
  sed "s/@MODULE@/${pair#*:}/" packaging/linux/launcher.py > "$S/usr/bin/${pair%%:*}"
  chmod 755 "$S/usr/bin/${pair%%:*}"
done
install -m644 src/odm_linux/data/odm-linux.desktop "$S/usr/share/applications/"
install -m644 src/odm_linux/data/odm-linux.svg "$S/usr/share/icons/hicolor/scalable/apps/"
install -m644 packaging/linux/odm-server.service "$S/usr/lib/systemd/user/"
for m in packaging/man/*.1; do gzip -9n < "$m" > "$S/usr/share/man/man1/$(basename "$m").gz"; done
cp README.md CHANGELOG.md SECURITY.md "$S/usr/share/doc/odm-linux/"
cp -r docs "$S/usr/share/doc/odm-linux/"
install -m644 LICENSE "$S/usr/share/licenses/odm-linux/"
find "$S" -type d -exec chmod 755 {} +; find "$S/usr/lib" "$S/usr/share" -type f -exec chmod 644 {} +

cp packaging/linux/nfpm.yaml packaging/linux/postinstall.sh packaging/linux/preremove.sh "$WORK/"
mkdir -p "$OUT"
export ODM_VERSION=$VERSION
export ODM_HOMEPAGE=${ODM_HOMEPAGE:-$(sed -n 's/^Homepage = "\(.*\)"/\1/p' pyproject.toml)}
export ODM_MAINTAINER_EMAIL=${ODM_MAINTAINER_EMAIL:-90601890+Guy008@users.noreply.github.com}
run_nfpm() {
  if command -v nfpm >/dev/null; then (cd "$WORK" && nfpm "$@")
  else
    ENGINE=$(command -v docker || command -v podman) || { echo "need nfpm, docker or podman" >&2; exit 1; }
    "$ENGINE" run --rm -u "$(id -u):$(id -g)" -v "$WORK:/w" -v "$OUT:/out" -w /w \
      -e ODM_VERSION -e ODM_HOMEPAGE -e ODM_MAINTAINER_EMAIL goreleaser/nfpm:latest "$@"
  fi
}
for fmt in deb rpm archlinux; do
  if command -v nfpm >/dev/null; then run_nfpm package -p "$fmt" -t "$OUT/"
  else run_nfpm package -p "$fmt" -t /out/; fi
done
( cd "$OUT" && sha256sum odm-linux* > SHA256SUMS )
ls -l "$OUT"
