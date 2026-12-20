#!/usr/bin/env bash
# ODM Linux installer - per user, no root needed.
#
#   ./install.sh            install (or upgrade) from this folder, with the GUI
#   ./install.sh --no-gui   command line only (no PySide6, ~100 MB smaller)
#
# Uses pipx when available; otherwise a private virtualenv in
# ~/.local/share/odm-linux/venv. Commands go to ~/.local/bin.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GUI=1
for arg in "$@"; do
    case "$arg" in
        --no-gui) GUI=0 ;;
        -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

command -v python3 >/dev/null || die "python3 not found. Install Python 3.10 or newer with your package manager."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' \
    || die "Python 3.10 or newer is needed (found $(python3 -V 2>&1))."

SPEC="$ROOT"
[ "$GUI" = 1 ] && SPEC="$ROOT[gui]"
BIN="$HOME/.local/bin"
mkdir -p "$BIN"

if command -v pipx >/dev/null; then
    say "Installing with pipx"
    pipx install --force "$SPEC"
    ODM="$(command -v odm || echo "$BIN/odm")"
else
    VENV="${XDG_DATA_HOME:-$HOME/.local/share}/odm-linux/venv"
    say "Installing into $VENV"
    python3 -m venv --help >/dev/null 2>&1 \
        || die "python3 venv module missing (Debian/Ubuntu: sudo apt install python3-venv)."
    [ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
    "$VENV/bin/python" -m pip install -q --upgrade pip
    "$VENV/bin/python" -m pip install -q --upgrade "$SPEC"
    for cmd in odm odm-gui odm-server; do
        [ -x "$VENV/bin/$cmd" ] || continue
        target="$BIN/$cmd"
        if [ -e "$target" ] && [ ! -L "$target" ]; then
            echo "  skip $target (exists and is not a link)" >&2; continue
        fi
        ln -sfn "$VENV/bin/$cmd" "$target"
    done
    ODM="$BIN/odm"
fi

if [ "$GUI" = 1 ]; then
    say "Adding the application-menu entry"
    "$ODM" desktop
fi

say "Done: $("$ODM" --version)"
case ":$PATH:" in
    *":$BIN:"*) ;;
    *) echo "Note: $BIN is not in your PATH. Add it, e.g.:  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc" ;;
esac
echo "Start with:  odm discover     or open 'ODM Linux' from the menu (odm-gui)."
