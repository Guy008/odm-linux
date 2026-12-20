"""Main window - same three-column layout as ODM:
device list | device card + section links | section."""
from __future__ import annotations

from urllib.parse import urlsplit

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit,
                               QPushButton, QScrollArea, QSplitter, QStackedWidget, QVBoxLayout,
                               QWidget)

from .. import __version__, config
from ..onvif.client import OnvifDevice, OnvifError, normalize_xaddr
from ..onvif.discovery import DiscoveredDevice, discover, expand_targets, local_networks
from ..onvif.soap import aslist, get
from . import sections_device as sd
from . import sections_media as sm
from .common import Context, error_text, group_label, hline, run_async

DEVICE_LINKS = [("Identification", sd.IdentificationSection, None),
                ("Time settings", sd.TimeSection, None),
                ("Maintenance", sd.MaintenanceSection, None),
                ("Network settings", sd.NetworkSection, None),
                ("User management", sd.UsersSection, None),
                ("System log", sd.SystemLogSection, None),
                ("Relays", sd.RelaysSection, None),
                ("Web page", sd.WebPageSection, None),
                ("Events", sd.EventsSection, "events"),
                ("ONVIF explorer", sd.ExplorerSection, None)]
CHANNEL_LINKS = [("Live video", sm.LiveVideoSection, "media"),
                 ("Video streaming", sm.VideoStreamingSection, "media"),
                 ("Imaging settings", sm.ImagingSection, "imaging"),
                 ("Profiles", sm.ProfilesSection, "media"),
                 ("PTZ control", sm.PtzSection, "ptz"),
                 ("Analytics and rules", sm.AnalyticsSection, "analytics")]


class SettingsDialog(QDialog):
    def __init__(self, parent, cfg: dict):
        super().__init__(parent)
        self.setWindowTitle("Discovery settings")
        self.resize(560, 480)
        lay = QVBoxLayout(self)
        note = QLabel("Standard ONVIF discovery is a multicast probe. Many Wi-Fi cameras never receive it, "
                      "so ODM Linux can also send the probe directly to each address of the networks "
                      "listed here (one small UDP packet per address).")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addWidget(group_label("Camera networks to probe (one per line: 192.168.0.0/24 or 192.168.0.100-120)"))
        self.nets = QPlainTextEdit("\n".join(cfg.get("sweep_networks", [])))
        lay.addWidget(self.nets, 1)
        lay.addWidget(group_label("Never probe (one per line), e.g. decoy or sensitive hosts"))
        self.exclude = QPlainTextEdit("\n".join(cfg.get("sweep_exclude", [])))
        self.exclude.setMaximumHeight(80)
        lay.addWidget(self.exclude)
        self.sweep_local = QCheckBox("Also probe every address of all local subnets (%s)"
                                     % (", ".join(local_networks()) or "none"))
        self.sweep_local.setChecked(bool(cfg.get("sweep_local_subnets")))
        lay.addWidget(self.sweep_local)
        warn = QLabel("Leave this off on networks with intrusion detection or decoy hosts: probing every "
                      "address there can raise an alarm.")
        warn.setWordWrap(True)
        warn.setStyleSheet("color: palette(mid);")
        lay.addWidget(warn)
        lay.addWidget(group_label("ODM server (for computers that cannot reach the cameras directly)"))
        srv = cfg.get("server") or {}
        form = QFormLayout()
        self.server_url = QLineEdit(srv.get("url", ""))
        self.server_url.setPlaceholderText("e.g. 192.168.1.10:8790  (empty = talk to cameras directly)")
        self.server_token = QLineEdit(srv.get("token", ""))
        self.server_token.setEchoMode(QLineEdit.Password)
        form.addRow("Server", self.server_url)
        form.addRow("Access token", self.server_token)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    @staticmethod
    def _lines(w) -> list[str]:
        return [l.strip() for l in w.toPlainText().splitlines() if l.strip()]

    def _ok(self):
        try:
            expand_targets(self.networks(), self.excluded())
        except ValueError as e:
            return QMessageBox.warning(self, "Discovery settings", str(e))
        self.accept()

    def networks(self) -> list[str]:
        return self._lines(self.nets)

    def excluded(self) -> list[str]:
        return self._lines(self.exclude)


class MainWindow(QMainWindow):
    found = Signal(object)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ODM Linux %s - ONVIF Device Manager" % __version__)
        self.resize(1360, 820)
        self.cfg = config.load()
        self.devices: dict[str, DiscoveredDevice] = {}   # xaddr -> record
        self.dev: OnvifDevice | None = None
        self.profiles: list[dict] = []
        self.services: dict = {}
        self.section = None
        self.section_cls = None
        self._gen = 0
        self._scanning = False
        self.found.connect(self._add_device)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self._build_left())
        split.addWidget(self._build_middle())
        self.host = QStackedWidget()
        self.placeholder = QLabel("Select a device on the left.")
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.host.addWidget(self.placeholder)
        split.addWidget(self.host)
        split.setStretchFactor(2, 1)
        split.setSizes([300, 300, 760])
        self.setCentralWidget(split)
        self.statusBar().showMessage("Ready")
        self.conn = None
        for target in ([] if self.remote_mode() else self.cfg.get("manual_devices", [])):
            x = normalize_xaddr(target)
            self._add_device(DiscoveredDevice(address=urlsplit(x).hostname or "", xaddrs=[x]), manual=True)
        QTimer.singleShot(100, self.refresh)

    # ------------------------------------------------------------------ left
    def _build_left(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        acc = self.cfg.get("default_account", {})
        self.user = QLineEdit(acc.get("username", ""))
        self.password = QLineEdit(acc.get("password", ""))
        self.password.setEchoMode(QLineEdit.Password)
        self.password.returnPressed.connect(self.login)
        form.addRow("Name", self.user)
        form.addRow("Password", self.password)
        lay.addLayout(form)
        row = QHBoxLayout()
        self.only_this = QCheckBox("Only for this device")
        self.only_this.setToolTip("Store this account for the selected device instead of as the default")
        row.addWidget(self.only_this, 1)
        b = QPushButton("Log in")
        b.clicked.connect(self.login)
        self.login_btn = b
        row.addWidget(b)
        lay.addLayout(row)
        lay.addWidget(hline())
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Search devices...")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self._filter)
        lay.addWidget(self.filter)
        self.list = QListWidget()
        self.list.setAlternatingRowColors(True)
        self.list.currentItemChanged.connect(self._device_selected)
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh)
        add = QPushButton("Add...")
        add.setToolTip("Add a device by address")
        add.clicked.connect(self.add_manual)
        rem = QPushButton("Remove")
        rem.setToolTip("Remove a manually added device")
        rem.clicked.connect(self.remove_manual)
        st = QPushButton("Settings")
        st.clicked.connect(self.settings)
        for b in (self.refresh_btn, add, rem, st):
            row.addWidget(b)
        lay.addLayout(row)
        return w

    # ------------------------------------------------------------------ middle
    def _build_middle(self) -> QWidget:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        w = QWidget()
        lay = QVBoxLayout(w)
        self.card_name = QLabel("")
        f = QFont(self.card_name.font())
        f.setBold(True)
        f.setPointSizeF(f.pointSizeF() * 1.2)
        self.card_name.setFont(f)
        self.card_name.setWordWrap(True)
        lay.addWidget(self.card_name)
        self.card_info = QLabel("")
        self.card_info.setWordWrap(True)
        self.card_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.card_info)
        self.thumb = QLabel("")
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setFixedHeight(150)
        self.thumb.setStyleSheet("background:#101010; color:#999999;")
        lay.addWidget(self.thumb)
        lay.addWidget(group_label("Device"))
        self.link_buttons: list[tuple[QPushButton, type, str | None]] = []
        for text, cls, need in DEVICE_LINKS:
            lay.addWidget(self._link(text, cls, need))
        lay.addWidget(group_label("Video channel"))
        self.profile_box = QComboBox()
        self.profile_box.currentIndexChanged.connect(self._profile_changed)
        lay.addWidget(self.profile_box)
        for text, cls, need in CHANNEL_LINKS:
            lay.addWidget(self._link(text, cls, need))
        lay.addStretch(1)
        area.setWidget(w)
        self._set_links_enabled(False)
        return area

    def _link(self, text, cls, need) -> QPushButton:
        b = QPushButton(text)
        b.setCheckable(True)
        b.setStyleSheet("text-align:left; padding:5px 10px;")
        b.clicked.connect(lambda _=False, c=cls: self.open_section(c))
        self.link_buttons.append((b, cls, need))
        return b

    def _set_links_enabled(self, on: bool):
        for b, cls, need in self.link_buttons:
            ok = on and (need is None or need in self.services)
            if cls in (sm.LiveVideoSection, sm.VideoStreamingSection, sm.ImagingSection, sm.PtzSection,
                       sm.AnalyticsSection):
                ok = ok and bool(self.profiles)
            b.setEnabled(ok)
            b.setChecked(self.section_cls is cls and ok)

    # ------------------------------------------------------------------ discovery
    def refresh(self):
        if self._scanning:
            return
        self._scanning = True
        self.refresh_btn.setEnabled(False)
        self._apply_mode()
        if self.remote_mode():
            return self._refresh_remote()
        self.statusBar().showMessage("Searching for devices...")
        try:
            unicast = config.sweep_targets(self.cfg)
        except ValueError:
            unicast = []
        unicast += [urlsplit(normalize_xaddr(m)).hostname or "" for m in self.cfg.get("manual_devices", [])]
        if not self.cfg.get("sweep_networks") and not self.cfg.get("sweep_local_subnets"):
            self.statusBar().showMessage("Searching (multicast only - add your camera network under Settings "
                                         "if cameras are missing)...")

        def done(_res, err):
            self._scanning = False
            self.refresh_btn.setEnabled(True)
            self.statusBar().showMessage("Search failed: %s" % err if err else "%d device(s)" % self.list.count())

        run_async(lambda: discover(3.0, unicast=[u for u in unicast if u] or None, on_found=self.found.emit), done)

    # ------------------------------------------------------------------ server mode
    def remote_mode(self) -> bool:
        return bool((self.cfg.get("server") or {}).get("url"))

    def _connection(self):
        from ..remote import ServerConnection
        if getattr(self, "conn", None) is None:
            srv = self.cfg.get("server") or {}
            self.conn = ServerConnection(srv.get("url", ""), srv.get("token", ""))
        return self.conn

    def _apply_mode(self):
        remote = self.remote_mode()
        for w in (self.user, self.password, self.only_this, self.login_btn):
            w.setEnabled(not remote)
        self.user.setPlaceholderText("kept on the server" if remote else "")
        self.password.setPlaceholderText("kept on the server" if remote else "")

    def _refresh_remote(self):
        conn = self._connection()
        self.statusBar().showMessage("Loading cameras from %s..." % conn.url)
        self.list.clear()

        def work():
            return conn.info(), conn.devices()

        def done(res, err):
            self._scanning = False
            self.refresh_btn.setEnabled(True)
            if err:
                return self.statusBar().showMessage("Server: %s" % error_text(err))
            info, devs = res
            for d in devs:
                rec = DiscoveredDevice(address=urlsplit(d["xaddr"]).hostname or "", xaddrs=[d["xaddr"]],
                                       scopes=["onvif://www.onvif.org/name/%s" % d["name"]])
                self._add_device(rec)
                for i in range(self.list.count()):
                    if self.list.item(i).data(Qt.UserRole) is rec:
                        self.list.item(i).setData(Qt.UserRole + 2, d["name"])
            self.statusBar().showMessage("%d camera(s) via %s%s" % (
                len(devs), conn.url, "" if info.get("allow_writes") else "  -  read-only (changes are off on the server)"))

        run_async(work, done)

    def _add_device(self, d: DiscoveredDevice, manual: bool = False):
        key = d.xaddr
        for i in range(self.list.count()):
            it = self.list.item(i)
            old: DiscoveredDevice = it.data(Qt.UserRole)
            if old.xaddr == key or (old.address == d.address and
                                    urlsplit(old.xaddr).port == urlsplit(key).port):
                if d.scopes:
                    old.scopes, old.types, old.epr = d.scopes, d.types, d.epr
                    it.setText(self._item_text(old))
                return
        it = QListWidgetItem(self._item_text(d))
        it.setData(Qt.UserRole, d)
        it.setData(Qt.UserRole + 1, manual)
        it.setSizeHint(QSize(0, 44))
        # keep the list ordered by address
        key_of = lambda dev: tuple(int(p) if p.isdigit() else 0 for p in dev.address.split("."))
        row = 0
        while row < self.list.count() and key_of(self.list.item(row).data(Qt.UserRole)) <= key_of(d):
            row += 1
        self.list.insertItem(row, it)
        self._filter()

    @staticmethod
    def _item_text(d: DiscoveredDevice) -> str:
        u = urlsplit(d.xaddr)
        addr = u.hostname or d.address
        if u.port and u.port != 80:
            addr += ":%d" % u.port
        return "%s\n%s%s" % (d.name or "(unnamed device)", addr, "  ·  " + d.hardware if d.hardware else "")

    def _filter(self):
        needle = self.filter.text().lower()
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setHidden(bool(needle) and needle not in it.text().lower())

    def add_manual(self):
        text, ok = QInputDialog.getText(self, "Add device", "Address (IP, IP:port or device service URL):")
        if not ok or not text.strip():
            return
        x = normalize_xaddr(text)
        lst = self.cfg.setdefault("manual_devices", [])
        if x not in lst:
            lst.append(x)
            config.save(self.cfg)
        self._add_device(DiscoveredDevice(address=urlsplit(x).hostname or "", xaddrs=[x]), manual=True)
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole).xaddr == x:
                self.list.setCurrentRow(i)

    def remove_manual(self):
        it = self.list.currentItem()
        if not it:
            return
        d: DiscoveredDevice = it.data(Qt.UserRole)
        lst = self.cfg.get("manual_devices", [])
        if d.xaddr in lst:
            lst.remove(d.xaddr)
            config.save(self.cfg)
        self.list.takeItem(self.list.row(it))

    def settings(self):
        dlg = SettingsDialog(self, self.cfg)
        if dlg.exec():
            self.cfg["sweep_local_subnets"] = dlg.sweep_local.isChecked()
            self.cfg["sweep_networks"] = dlg.networks()
            self.cfg["sweep_exclude"] = dlg.excluded()
            self.cfg["server"] = {"url": dlg.server_url.text().strip(), "token": dlg.server_token.text().strip()}
            self.conn = None
            config.save(self.cfg)
            self.refresh()

    # ------------------------------------------------------------------ account
    def _account_key(self, dev: OnvifDevice) -> str:
        return urlsplit(dev.xaddr).netloc

    def _account(self, dev: OnvifDevice) -> tuple[str, str, bool]:
        acc = self.cfg.get("accounts", {}).get(self._account_key(dev))
        if acc:
            return acc.get("username", ""), acc.get("password", ""), True
        d = self.cfg.get("default_account", {})
        return d.get("username", ""), d.get("password", ""), False

    def login(self):
        entry = {"username": self.user.text().strip(), "password": self.password.text()}
        if self.only_this.isChecked() and self.dev is not None:
            self.cfg.setdefault("accounts", {})[self._account_key(self.dev)] = entry
        else:
            self.cfg["default_account"] = entry
            if self.dev is not None:
                self.cfg.get("accounts", {}).pop(self._account_key(self.dev), None)
        config.save(self.cfg)
        if self.dev is not None:
            self._device_selected(self.list.currentItem())

    def account_changed(self, dev: OnvifDevice):
        """A section changed the password of the account we are logged in with."""
        entry = {"username": dev.username or "", "password": dev.password}
        key = self._account_key(dev)
        if key in self.cfg.get("accounts", {}):
            self.cfg["accounts"][key] = entry
        else:
            self.cfg.setdefault("accounts", {})[key] = entry
        config.save(self.cfg)

    # ------------------------------------------------------------------ device card
    def _device_selected(self, item, _prev=None):
        self._close_section()
        self._gen += 1
        self.profiles, self.services = [], {}
        self.profile_box.blockSignals(True)
        self.profile_box.clear()
        self.profile_box.blockSignals(False)
        self.thumb.clear()
        if item is None:
            self.dev = None
            self.card_name.setText("")
            self.card_info.setText("")
            return self._set_links_enabled(False)
        d: DiscoveredDevice = item.data(Qt.UserRole)
        remote_name = item.data(Qt.UserRole + 2)
        if remote_name:
            from ..remote import RemoteDevice
            self.dev = RemoteDevice(self._connection(), remote_name, d.xaddr)
            self.card_name.setText(remote_name)
            self.card_info.setText("%s\nConnecting via server..." % d.xaddr)
            self._set_links_enabled(False)
            return self.refresh_card(open_default=True)
        self.dev = OnvifDevice(d.xaddr)
        user, pw, own = self._account(self.dev)
        self.dev.set_credentials(user, pw)
        for w, v in ((self.user, user), (self.password, pw)):
            w.blockSignals(True)
            w.setText(v)
            w.blockSignals(False)
        self.only_this.setChecked(own)
        self.card_name.setText(d.name or d.address)
        self.card_info.setText("%s\nConnecting..." % d.xaddr)
        self._set_links_enabled(False)
        self.refresh_card(open_default=True)

    def refresh_card(self, open_default: bool = False):
        dev = self.dev
        if dev is None:
            return
        gen = self._gen

        def work():
            out = {"services": dev.services(refresh=True)}
            out["info"] = dev.info()
            try:
                out["nl"] = dev.name_location()
            except OnvifError:
                out["nl"] = ("", "")
            try:
                out["profiles"] = dev.profiles() if "media" in out["services"] else []
            except OnvifError as e:
                if e.not_authorized:
                    raise
                out["profiles"] = []
            return out

        def done(out, err):
            if gen != self._gen:
                return
            if err:
                text = error_text(err)
                if getattr(dev, "remote", False) and getattr(err, "not_authorized", False):
                    text = ("The ODM server has no working ONVIF account for this camera. "
                            "It is set on the server (odm account set ...). [%s]" % err)
                self.card_info.setText("%s\n\n%s" % (dev.xaddr, text))
                self.statusBar().showMessage(text)
                self.services = {}
                self._set_links_enabled(False)
                if getattr(err, "not_authorized", False):
                    self.user.setFocus()
                return
            i = out["info"] or {}
            name, loc = out["nl"]
            self.card_name.setText(name or i.get("Model", "") or dev.host)
            lines = [dev.host + (":%d" % urlsplit(dev.xaddr).port if urlsplit(dev.xaddr).port else ""),
                     " ".join(x for x in (i.get("Manufacturer", ""), i.get("Model", "")) if x),
                     "Firmware %s" % i.get("FirmwareVersion", "?")]
            if loc:
                lines.append("Location: %s" % loc)
            self.card_info.setText("\n".join(l for l in lines if l))
            self.services = out["services"]
            keep = self.profile_box.currentData()
            self.profiles = out["profiles"]
            self.profile_box.blockSignals(True)
            self.profile_box.clear()
            for p in self.profiles:
                ve = p.get("VideoEncoderConfiguration") or {}
                self.profile_box.addItem("%s  [%s %sx%s]" % (
                    p.get("Name", p.get("@token", "")), ve.get("Encoding", "-"),
                    get(ve, "Resolution", "Width", default="-"), get(ve, "Resolution", "Height", default="-")),
                    p.get("@token", ""))
            idx = self.profile_box.findData(keep) if keep else -1
            self.profile_box.setCurrentIndex(max(idx, 0) if self.profiles else -1)
            self.profile_box.blockSignals(False)
            self._set_links_enabled(True)
            self.statusBar().showMessage("Connected to %s" % dev.host)
            self._load_thumb()
            if open_default and self.section is None:
                self.open_section(sd.IdentificationSection)

        run_async(work, done)

    def _load_thumb(self):
        dev, gen = self.dev, self._gen
        tok = self.profile_box.currentData()
        if dev is None or not tok:
            return self.thumb.setText("no video")

        def done(data, err):
            if gen != self._gen:
                return
            if err:
                return self.thumb.setText("no snapshot")
            img = QImage.fromData(data)
            if not img.isNull():
                self.thumb.setPixmap(QPixmap.fromImage(img).scaled(self.thumb.size(), Qt.KeepAspectRatio,
                                                                   Qt.SmoothTransformation))

        run_async(lambda: dev.snapshot(tok), done)

    def current_profile(self) -> dict | None:
        tok = self.profile_box.currentData()
        return next((p for p in self.profiles if p.get("@token") == tok), None)

    def select_profile(self, token: str):
        i = self.profile_box.findData(token)
        if i >= 0:
            self.profile_box.setCurrentIndex(i)

    def _profile_changed(self):
        self._load_thumb()
        if self.section_cls in (c for _, c, _ in CHANNEL_LINKS) and self.section_cls is not sm.ProfilesSection:
            self.open_section(self.section_cls)

    # ------------------------------------------------------------------ sections
    def _close_section(self):
        if self.section is not None:
            self.section.stop()
            self.host.removeWidget(self.section)
            self.section.deleteLater()
            self.section = None
        self.host.setCurrentWidget(self.placeholder)

    def open_section(self, cls):
        if self.dev is None:
            return
        self._close_section()
        self.section_cls = cls
        self.section = cls(Context(self.dev, self.current_profile(), self))
        self.host.addWidget(self.section)
        self.host.setCurrentWidget(self.section)
        for b, c, _ in self.link_buttons:
            b.setChecked(c is cls)

    def closeEvent(self, ev):
        self._close_section()
        super().closeEvent(ev)
