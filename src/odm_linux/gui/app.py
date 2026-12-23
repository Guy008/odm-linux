from __future__ import annotations

import sys


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        if getattr(sys, "frozen", False):  # bundled build: Qt is inside, a system library is missing
            print("odm-gui could not load Qt: %s\nInstall your distribution's OpenGL/EGL and "
                  "xkbcommon libraries (e.g. libgl1 libegl1 libxkbcommon0 on Debian/Ubuntu)." % e,
                  file=sys.stderr)
            return 1
        print("odm-gui needs Qt for Python (PySide6 6.6 or newer), which is not installed.\n"
              "  Debian 13+/Ubuntu 25.04+: sudo apt install python3-pyside6.qtwidgets "
              "python3-pyside6.qtmultimedia python3-pyside6.qtmultimediawidgets python3-pyside6.qtsvg\n"
              "  Fedora:  sudo dnf install python3-pyside6      Arch:  sudo pacman -S pyside6\n"
              "  Older distributions (Debian 12, Ubuntu 22.04/24.04): pipx install 'odm-linux[gui]'\n"
              "  More: https://github.com/Guy008/odm-linux/blob/main/docs/INSTALL.md", file=sys.stderr)
        return 1
    from .main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("ODM Linux")
    app.setDesktopFileName("odm-linux")
    from importlib.resources import files
    from PySide6.QtGui import QIcon
    app.setWindowIcon(QIcon(str(files("odm_linux") / "data" / "odm-linux.svg")))
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
