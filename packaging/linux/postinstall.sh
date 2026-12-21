#!/bin/sh
# Byte-compile once so the programs start fast (the folder is not user-writable).
python3 -m compileall -q /usr/lib/odm-linux >/dev/null 2>&1 || true
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
exit 0
