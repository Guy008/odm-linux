"""Shared GUI plumbing: background tasks, section base class, small widgets."""
from __future__ import annotations

import traceback

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import (QFormLayout, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QScrollArea, QSizePolicy, QStackedLayout, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from ..onvif.client import OnvifDevice, OnvifError

POOL = QThreadPool.globalInstance()
POOL.setMaxThreadCount(max(8, POOL.maxThreadCount()))
_live: set = set()


class _Signals(QObject):
    done = Signal(object, object)  # result, error


class _Task(QRunnable):
    def __init__(self, fn, signals):
        super().__init__()
        self.fn, self.signals = fn, signals

    def run(self):
        try:
            res, err = self.fn(), None
        except OnvifError as e:
            res, err = None, e
        except Exception as e:  # programming / parsing error: keep the trace for the log
            traceback.print_exc()
            res, err = None, OnvifError("%s: %s" % (type(e).__name__, e))
        try:
            self.signals.done.emit(res, err)
        except RuntimeError:
            pass  # receiver already destroyed


def run_async(fn, callback) -> None:
    """Run fn() in the thread pool; callback(result, error) runs in the GUI thread."""
    sig = _Signals()
    _live.add(sig)

    def finish(res, err):
        _live.discard(sig)
        try:
            callback(res, err)
        except RuntimeError:
            pass  # widget deleted while the task ran

    sig.done.connect(finish, Qt.QueuedConnection)
    POOL.start(_Task(fn, sig))


def error_text(err: Exception) -> str:
    if isinstance(err, OnvifError):
        if err.not_authorized:
            return "Not authorized - check the name and password (top left). [%s]" % err
        if err.not_supported:
            return "Not supported by this device. [%s]" % err
    return str(err)


class Context:
    """What a section needs: the device, the selected profile, the main window."""

    def __init__(self, dev: OnvifDevice, profile: dict | None, main):
        self.dev = dev
        self.profile = profile
        self.main = main

    @property
    def profile_token(self) -> str:
        return (self.profile or {}).get("@token", "")


class Section(QWidget):
    title = ""

    def __init__(self, ctx: Context):
        super().__init__()
        self.ctx = ctx
        self.dev = ctx.dev
        self._alive = True
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        head = QLabel(self.title)
        f = QFont(head.font())
        f.setPointSizeF(f.pointSizeF() * 1.35)
        f.setBold(True)
        head.setFont(f)
        outer.addWidget(head)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        outer.addWidget(self.status)
        self.body = QVBoxLayout()
        outer.addLayout(self.body, 1)
        self.buttons = QHBoxLayout()
        self.buttons.addStretch(1)
        outer.addLayout(self.buttons)
        self.build()
        QTimer.singleShot(0, self.load)

    # -- to override
    def build(self): ...
    def load(self): ...

    def stop(self):
        """Called when the section is replaced; release streams/subscriptions."""
        self._alive = False

    # -- helpers
    def set_status(self, text: str = "", kind: str = "info"):
        color = {"info": "palette(mid)", "error": "#c0392b", "ok": "#1e8449"}.get(kind, "palette(mid)")
        self.status.setStyleSheet("color: %s;" % color)
        self.status.setText(text)

    def run(self, fn, ok=None, *, busy: str = "Loading...", done: str = "", fail=None):
        self.set_status(busy)

        def cb(res, err):
            if not self._alive:
                return
            if err is not None:
                self.set_status(error_text(err), "error")
                if fail:
                    fail(err)
                return
            self.set_status(done, "ok" if done else "info")
            if ok:
                ok(res)

        run_async(fn, cb)

    def add_button(self, text: str, slot, *, primary: bool = False) -> QPushButton:
        b = QPushButton(text)
        if primary:
            b.setDefault(True)
        b.clicked.connect(slot)
        self.buttons.addWidget(b)
        return b

    def confirm(self, text: str, *, title: str = "Please confirm", danger: bool = False) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning if danger else QMessageBox.Question)
        box.setWindowTitle(title)
        box.setText(text)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Cancel)
        return box.exec() == QMessageBox.Yes

    def scrolled_form(self) -> QFormLayout:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        form = QFormLayout(inner)
        form.setLabelAlignment(Qt.AlignRight)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        area.setWidget(inner)
        self.body.addWidget(area, 1)
        return form


def group_label(text: str) -> QLabel:
    lab = QLabel(text)
    f = QFont(lab.font())
    f.setBold(True)
    lab.setFont(f)
    lab.setContentsMargins(0, 10, 0, 2)
    return lab


class DataTree(QTreeWidget):
    """Read-only tree view of a parsed ONVIF answer."""

    def __init__(self):
        super().__init__()
        self.setHeaderLabels(["Name", "Value"])
        self.setAlternatingRowColors(True)
        self.setColumnWidth(0, 280)

    def show_data(self, data, expand_depth: int = 2):
        self.clear()
        self._add(self.invisibleRootItem(), data)
        self.expandToDepth(expand_depth - 1)

    def _add(self, parent, data, name: str | None = None):
        if isinstance(data, dict):
            node = parent if name is None else QTreeWidgetItem(parent, [name, ""])
            summary = []
            for k, v in data.items():
                if k.startswith("@") or k == "#text":
                    summary.append("%s=%s" % (k.lstrip("@#"), v))
                    QTreeWidgetItem(node, [k, str(v)])
                else:
                    self._add(node, v, k)
            if name is not None and summary:
                node.setText(1, "  ".join(summary))
        elif isinstance(data, list):
            for i, item in enumerate(data):
                self._add(parent, item, "%s [%d]" % (name or "item", i))
        else:
            QTreeWidgetItem(parent, [name or "", "" if data is None else str(data)])


class VideoPane(QWidget):
    """Live view: RTSP through Qt Multimedia, falling back to snapshot polling."""

    info = Signal(str)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.stack = QStackedLayout(self)
        self.label = QLabel("No video")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("background:#101010; color:#bbbbbb;")
        self.stack.addWidget(self.label)
        self.video = None
        self.player = None
        self._dev = None
        self._token = ""
        self._gen = 0
        self._mode = "idle"
        self._busy = False
        self._last_jpeg = b""
        self.timer = QTimer(self)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self._poll_snapshot)
        try:
            from PySide6.QtMultimedia import QMediaPlayer
            from PySide6.QtMultimediaWidgets import QVideoWidget
            self.video = QVideoWidget()
            self.stack.addWidget(self.video)
            self.player = QMediaPlayer(self)
            self.player.setVideoOutput(self.video)
            self.player.errorOccurred.connect(self._player_error)
            self.player.mediaStatusChanged.connect(self._player_status)
        except Exception:
            self.player = None

    # -- public
    def play(self, dev: OnvifDevice, profile_token: str, *, prefer_snapshots: bool = False):
        self.stop()
        self._dev, self._token = dev, profile_token
        self._gen += 1
        gen = self._gen
        if self.player is None or prefer_snapshots:
            return self._start_snapshots("Snapshot mode")
        self.label.setText("Connecting...")
        self.stack.setCurrentWidget(self.label)

        def got(uri, err):
            if gen != self._gen:
                return
            if err or not uri:
                return self._start_snapshots("No stream URI (%s) - snapshot mode" % (err or "empty"))
            self._mode = "rtsp"
            self.info.emit("Live stream (RTSP)")
            self.stack.setCurrentWidget(self.video)
            self.player.setSource(QUrl(uri))
            self.player.play()

        run_async(lambda: dev.authed_uri(dev.stream_uri(profile_token)), got)

    def stop(self):
        self._gen += 1
        self.timer.stop()
        self._mode = "idle"
        if self.player is not None:
            self.player.stop()
            self.player.setSource(QUrl())
        self.stack.setCurrentWidget(self.label)

    def snapshot_bytes(self) -> bytes:
        return self._last_jpeg

    # -- internals
    def _player_error(self, _code, text):
        if self._mode == "rtsp":
            self._start_snapshots("Stream failed (%s) - snapshot mode" % (text or "player error"))

    def _player_status(self, status):
        from PySide6.QtMultimedia import QMediaPlayer
        if self._mode == "rtsp" and status in (QMediaPlayer.InvalidMedia, QMediaPlayer.EndOfMedia):
            self._start_snapshots("Stream ended - snapshot mode")

    def _start_snapshots(self, why: str):
        if self.player is not None:
            self.player.stop()
        self._mode = "snapshots"
        self.info.emit(why)
        self.label.setText("Loading snapshot...")
        self.stack.setCurrentWidget(self.label)
        self.timer.start()
        self._poll_snapshot()

    def _poll_snapshot(self):
        if self._busy or self._mode != "snapshots" or self._dev is None:
            return
        self._busy = True
        gen, dev, tok = self._gen, self._dev, self._token

        def got(data, err):
            self._busy = False
            if gen != self._gen:
                return
            if err:
                self.timer.stop()
                self.label.setText("No video: %s" % error_text(err))
                self.info.emit("No video available")
                return
            self._last_jpeg = data
            img = QImage.fromData(data)
            if not img.isNull():
                self.label.setPixmap(QPixmap.fromImage(img).scaled(
                    self.label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

        run_async(lambda: dev.snapshot(tok), got)


def hline() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setFrameShadow(QFrame.Sunken)
    return f
