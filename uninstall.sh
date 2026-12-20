#!/usr/bin/env bash
# Remove ODM Linux (installed by install.sh). Your settings in
# ~/.config/odm-linux are kept unless you pass --purge.
set -euo pipefail
PURGE=0; [ "${1:-}" = "--purge" ] && PURGE=1
BIN="$HOME/.local/bin"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"

command -v odm >/dev/null && odm desktop --remove || true
if command -v systemctl >/dev/null && systemctl --user is-enabled odm-server >/dev/null 2>&1; then
    systemctl --user disable --now odm-server || true
fi
rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/odm-server.service"
if command -v pipx >/dev/null && pipx list --short 2>/dev/null | grep -q '^odm-linux '; then
    pipx uninstall odm-linux
fi
for cmd in odm odm-gui odm-server; do
    [ -L "$BIN/$cmd" ] && case "$(readlink "$BIN/$cmd")" in *odm-linux/venv/*) rm -f "$BIN/$cmd" ;; esac
done
rm -rf "$DATA/odm-linux"
if [ "$PURGE" = 1 ]; then
    rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/odm-linux"
    echo "Removed ODM Linux and its settings."
else
    echo "Removed ODM Linux. Settings kept in ~/.config/odm-linux (use --purge to delete them)."
fi
