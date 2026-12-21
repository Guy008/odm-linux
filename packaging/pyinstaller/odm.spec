# PyInstaller spec: one folder with odm-gui (windowed), odm and odm-server
# (console) sharing the same Python + Qt runtime. Used for the Windows
# installer and the Linux AppImage.
#   pyinstaller --noconfirm packaging/pyinstaller/odm.spec
import os
import sys

HERE = os.path.dirname(os.path.abspath(SPEC))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)
ICON = os.path.join(HERE, "odm-linux.ico")
ICON = ICON if sys.platform == "win32" and os.path.exists(ICON) else None
datas = [(os.path.join(SRC, "odm_linux", "data"), "odm_linux/data")]
# Only the Qt modules the GUI uses: keeps the bundle small.
excludes = ["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQuick",
            "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtDataVisualization",
            "PySide6.QtPdf", "PySide6.QtQml", "tkinter"]


def analysis(script):
    return Analysis([os.path.join(HERE, script)], pathex=[SRC], datas=datas,
                    hiddenimports=["PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtSvg"],
                    excludes=excludes, noarchive=False)


a_gui, a_cli, a_srv = analysis("entry_gui.py"), analysis("entry_cli.py"), analysis("entry_server.py")


def exe(a, name, console):
    pyz = PYZ(a.pure)
    return EXE(pyz, a.scripts, [], exclude_binaries=True, name=name, console=console,
               icon=ICON, upx=False)


e_gui = exe(a_gui, "odm-gui", False)
e_cli = exe(a_cli, "odm", True)
e_srv = exe(a_srv, "odm-server", True)
coll = COLLECT(e_gui, a_gui.binaries, a_gui.datas,
               e_cli, a_cli.binaries, a_cli.datas,
               e_srv, a_srv.binaries, a_srv.datas,
               name="odm-linux", upx=False)
