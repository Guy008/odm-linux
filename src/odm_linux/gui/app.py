from __future__ import annotations

import sys


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("The GUI needs PySide6:  pip install 'odm-linux[gui]'", file=sys.stderr)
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
