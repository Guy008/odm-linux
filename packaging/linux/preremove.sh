#!/bin/sh
find /usr/lib/odm-linux -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
exit 0
