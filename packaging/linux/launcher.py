#!/usr/bin/python3
# Launcher installed by the distribution package (deb/rpm/pacman).
import sys
sys.path.insert(0, "/usr/lib/odm-linux")
from odm_linux.@MODULE@ import main  # noqa: E402
sys.exit(main())
