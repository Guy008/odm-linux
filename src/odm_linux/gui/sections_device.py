"""Device sections (ODM: Identification, Time settings, Maintenance, Network
settings, User management, System log, Relays, Web page, Events, ONVIF explorer)."""
from __future__ import annotations

import datetime as dt
import json

from PySide6.QtCore import QDateTime, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateTimeEdit, QDialog,
                               QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QHeaderView, QInputDialog, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem,
                               QTabWidget, QVBoxLayout, QWidget)

from ..onvif import soap
from ..onvif.client import SERVICES, OnvifError
from ..onvif.soap import as_bool, aslist, get
from .common import DataTree, Section, group_label, run_async


def _ro(text: str = "") -> QLineEdit:
    e = QLineEdit(text)
    e.setReadOnly(True)
    e.setFrame(False)
    e.setStyleSheet("background: transparent;")
    return e


def _table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setStretchLastSection(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    t.verticalHeader().setVisible(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setAlternatingRowColors(True)
    return t


def _net_host(h: str) -> dict:
    import ipaddress
    try:
        ip = ipaddress.ip_address(h)
        return {"Type": "IPv4", "IPv4Address": h} if ip.version == 4 else {"Type": "IPv6", "IPv6Address": h}
    except ValueError:
        return {"Type": "DNS", "DNSname": h}


def _host_str(h: dict) -> str:
    return h.get("IPv4Address") or h.get("IPv6Address") or h.get("DNSname") or ""


# ---------------------------------------------------------------- Identification
class IdentificationSection(Section):
    title = "Identification"

    def build(self):
        form = self.scrolled_form()
        self.name = QLineEdit()
        self.location = QLineEdit()
        form.addRow("Name", self.name)
        form.addRow("Location", self.location)
        self.fields = {}
        for key, label in (("Manufacturer", "Manufacturer"), ("Model", "Model"),
                           ("FirmwareVersion", "Firmware"), ("SerialNumber", "Serial number"),
                           ("HardwareId", "Hardware"), ("ip", "IP address"), ("mac", "MAC address"),
                           ("onvif", "ONVIF version"), ("uri", "URI")):
            self.fields[key] = _ro()
            form.addRow(label, self.fields[key])
        self.apply_btn = self.add_button("Apply", self.apply, primary=True)

    def load(self):
        dev = self.dev

        def work():
            out = {"info": dev.info(), "uri": dev.xaddr}
            for key, fn in (("nl", dev.name_location),
                            ("nics", lambda: aslist(get(dev.device("GetNetworkInterfaces"), "NetworkInterfaces"))),
                            ("caps", dev.capabilities)):
                try:
                    out[key] = fn()
                except OnvifError:
                    out[key] = None
            return out

        self.run(work, self.show)

    def show(self, d):
        for k, v in (d["info"] or {}).items():
            if k in self.fields:
                self.fields[k].setText(str(v))
        if d.get("nl"):
            self.name.setText(d["nl"][0])
            self.location.setText(d["nl"][1])
        ips, macs = [], []
        for n in d.get("nics") or []:
            macs.append(get(n, "Info", "HwAddress", default=""))
            cfg = get(n, "IPv4", "Config", default={}) or {}
            for src in ("Manual", "FromDHCP", "LinkLocal"):
                for a in aslist(cfg.get(src)):
                    if isinstance(a, dict) and a.get("Address"):
                        ips.append(a["Address"])
        self.fields["ip"].setText(", ".join(dict.fromkeys(ips)) or self.dev.host)
        self.fields["mac"].setText(", ".join(m for m in macs if m))
        vers = aslist(get(d.get("caps") or {}, "Device", "System", "SupportedVersions"))
        self.fields["onvif"].setText(", ".join("%s.%s" % (v.get("Major", "?"), v.get("Minor", "?"))
                                               for v in vers if isinstance(v, dict)))
        self.fields["uri"].setText(d["uri"])

    def apply(self):
        name, loc = self.name.text().strip(), self.location.text().strip()
        self.run(lambda: self.dev.set_name_location(name, loc),
                 lambda _: (self.ctx.main.refresh_card(), self.load()), busy="Saving...", done="Saved")


# ---------------------------------------------------------------- Time settings
class TimeSection(Section):
    title = "Time settings"

    def build(self):
        form = self.scrolled_form()
        self.dev_utc, self.dev_local, self.pc = _ro(), _ro(), _ro()
        self.offset = _ro()
        form.addRow("Device time (UTC)", self.dev_utc)
        form.addRow("Device time (local)", self.dev_local)
        form.addRow("This computer (UTC)", self.pc)
        form.addRow("Difference", self.offset)
        self.mode = _ro()
        form.addRow("Current mode", self.mode)
        self.tz = QLineEdit()
        self.tz.setPlaceholderText("POSIX TZ, e.g. CET-1CEST,M3.5.0,M10.5.0/3")
        form.addRow("Time zone", self.tz)
        self.dst = QCheckBox("Daylight saving time")
        form.addRow("", self.dst)

        form.addRow(group_label("Synchronise with this computer"))
        b = QPushButton("Sync with computer now")
        b.clicked.connect(self.sync_pc)
        form.addRow("", b)

        form.addRow(group_label("Set manually"))
        self.manual = QDateTimeEdit(QDateTime.currentDateTimeUtc())
        self.manual.setDisplayFormat("yyyy-MM-dd HH:mm:ss 'UTC'")
        self.manual.setCalendarPopup(True)
        b = QPushButton("Set this time")
        b.clicked.connect(self.set_manual)
        row = QHBoxLayout()
        row.addWidget(self.manual, 1)
        row.addWidget(b)
        form.addRow("Date / time", row)

        form.addRow(group_label("NTP"))
        self.ntp_dhcp = QCheckBox("Take NTP servers from DHCP")
        form.addRow("", self.ntp_dhcp)
        self.ntp = QLineEdit()
        self.ntp.setPlaceholderText("pool.ntp.org, 192.168.1.1")
        form.addRow("NTP servers", self.ntp)
        b = QPushButton("Use NTP")
        b.clicked.connect(self.use_ntp)
        form.addRow("", b)
        self.add_button("Refresh", self.load)

    def load(self):
        dev = self.dev

        def work():
            t = dev.system_time()
            off = dev.device_time_offset(refresh=True)
            try:
                ntp = get(dev.device("GetNTP"), "NTPInformation", default={}) or {}
            except OnvifError:
                ntp = None
            return t, off, ntp

        self.run(work, self.show)

    @staticmethod
    def _fmt(d) -> str:
        try:
            return "%04d-%02d-%02d %02d:%02d:%02d" % (
                int(d["Date"]["Year"]), int(d["Date"]["Month"]), int(d["Date"]["Day"]),
                int(d["Time"]["Hour"]), int(d["Time"]["Minute"]), int(d["Time"]["Second"]))
        except (KeyError, TypeError, ValueError):
            return ""

    def show(self, res):
        t, off, ntp = res
        self.dev_utc.setText(self._fmt(t.get("UTCDateTime")))
        self.dev_local.setText(self._fmt(t.get("LocalDateTime")))
        self.pc.setText(dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
        self.offset.setText("%+.0f s (device relative to this computer)" % off)
        self.mode.setText(t.get("DateTimeType", ""))
        self.tz.setText(get(t, "TimeZone", "TZ", default="") or "")
        self.dst.setChecked(as_bool(t.get("DaylightSavings")))
        self.manual.setDateTime(QDateTime.currentDateTimeUtc())
        if ntp is not None:
            self.ntp_dhcp.setChecked(as_bool(ntp.get("FromDHCP")))
            key = "NTPFromDHCP" if as_bool(ntp.get("FromDHCP")) else "NTPManual"
            hosts = aslist(ntp.get(key)) or aslist(ntp.get("NTPManual"))
            self.ntp.setText(", ".join(_host_str(h) for h in hosts if isinstance(h, dict)))

    def _common(self) -> dict:
        d = {"DaylightSavings": self.dst.isChecked()}
        if self.tz.text().strip():
            d["TimeZone"] = {"TZ": self.tz.text().strip()}
        return d

    def _set(self, when: dt.datetime | None):
        common = self._common()

        def work():
            now = when or dt.datetime.now(dt.timezone.utc)
            self.dev.device("SetSystemDateAndTime", {
                "DateTimeType": "Manual", **common,
                "UTCDateTime": {"Time": {"Hour": now.hour, "Minute": now.minute, "Second": now.second},
                                "Date": {"Year": now.year, "Month": now.month, "Day": now.day}}})

        self.run(work, lambda _: self.load(), busy="Setting time...", done="Time set")

    def sync_pc(self):
        self._set(None)

    def set_manual(self):
        self._set(self.manual.dateTime().toPython().replace(tzinfo=dt.timezone.utc))

    def use_ntp(self):
        common, from_dhcp = self._common(), self.ntp_dhcp.isChecked()
        hosts = [h.strip() for h in self.ntp.text().replace(";", ",").split(",") if h.strip()]

        def work():
            p = {"FromDHCP": from_dhcp}
            if not from_dhcp:
                p["NTPManual"] = [_net_host(h) for h in hosts]
            self.dev.device("SetNTP", p)
            self.dev.device("SetSystemDateAndTime", {"DateTimeType": "NTP", **common})

        self.run(work, lambda _: self.load(), busy="Switching to NTP...", done="NTP enabled")


# ---------------------------------------------------------------- Maintenance
class MaintenanceSection(Section):
    title = "Maintenance"

    def build(self):
        form = self.scrolled_form()
        self.fw = _ro()
        form.addRow("Firmware version", self.fw)

        def row(label, text, slot, note):
            b = QPushButton(text)
            b.clicked.connect(slot)
            lay = QHBoxLayout()
            lay.addWidget(b)
            n = QLabel(note)
            n.setWordWrap(True)
            lay.addWidget(n, 1)
            form.addRow(label, lay)

        form.addRow(group_label("Restart"))
        row("", "Reboot", self.reboot, "Restart the device. Streams drop for about a minute.")
        form.addRow(group_label("Factory reset"))
        row("", "Soft reset", lambda: self.reset("Soft"),
            "Reset settings but keep the network configuration.")
        row("", "Hard reset", lambda: self.reset("Hard"),
            "Reset everything including network settings. The device may need re-pairing.")
        form.addRow(group_label("Configuration backup"))
        row("", "Backup...", self.backup, "Save the device configuration to files (GetSystemBackup).")
        row("", "Restore...", self.restore, "Upload a configuration backup (RestoreSystem).")
        form.addRow(group_label("Firmware upgrade"))
        row("", "Upgrade firmware...", self.upgrade, "Upload a firmware image over HTTP (StartFirmwareUpgrade).")
        form.addRow(group_label("Diagnostics"))
        row("", "Support information", self.support, "Vendor diagnostic dump (GetSystemSupportInformation).")

    def load(self):
        self.run(self.dev.info, lambda i: self.fw.setText(i.get("FirmwareVersion", "")))

    def reboot(self):
        if self.confirm("Reboot %s now?" % self.dev.host, danger=True):
            self.run(lambda: self.dev.device("SystemReboot"),
                     lambda r: self.set_status("Reboot requested: %s" % (get(r, "Message", default="") or "ok"), "ok"),
                     busy="Sending reboot...")

    def reset(self, kind: str):
        word = "RESET"
        text, ok = QInputDialog.getText(
            self, "%s factory reset" % kind,
            "%s factory reset of %s.\nAll settings will be lost%s.\n\nType %s to confirm:" % (
                kind, self.dev.host, " including network settings and pairing" if kind == "Hard" else "", word))
        if ok and text.strip() == word:
            self.run(lambda: self.dev.device("SetSystemFactoryDefault", {"FactoryDefault": kind}),
                     busy="Sending reset...", done="%s reset requested" % kind)

    def backup(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder for the backup files")
        if not folder:
            return

        def work():
            import base64, os
            r = self.dev.device("GetSystemBackup")
            n = 0
            for f in aslist(get(r, "BackupFiles")):
                data = get(f, "Data")
                blob = soap.text_of(data)
                if isinstance(data, dict) and not blob:
                    raise OnvifError("backup uses MTOM attachments, which this device sent in a form that is not supported yet")
                name = os.path.basename(f.get("Name") or "backup%d.bin" % n) or "backup%d.bin" % n
                with open(os.path.join(folder, name), "wb") as fh:
                    fh.write(base64.b64decode(blob))
                n += 1
            return n

        self.run(work, lambda n: self.set_status("%d backup file(s) saved" % n, "ok"), busy="Downloading backup...")

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "Backup file to restore")
        if not path or not self.confirm("Restore the configuration of %s from\n%s ?" % (self.dev.host, path), danger=True):
            return

        def work():
            import base64, os
            with open(path, "rb") as fh:
                blob = base64.b64encode(fh.read()).decode()
            self.dev.device("RestoreSystem", {"BackupFiles": {"Name": os.path.basename(path), "Data": blob}})

        self.run(work, busy="Uploading backup...", done="Restore requested")

    def upgrade(self):
        path, _ = QFileDialog.getOpenFileName(self, "Firmware image")
        if not path or not self.confirm(
                "Upload\n%s\nas new firmware to %s?\n\nA wrong image can make the device unusable."
                % (path, self.dev.host), danger=True):
            return

        if getattr(self.dev, "remote", False):
            return self.set_status("Firmware upload is not available through the ODM server.", "error")

        def work():
            r = self.dev.device("StartFirmwareUpgrade")
            url = self.dev._fix_host(get(r, "UploadUri", default="") or "")
            if not url:
                raise OnvifError("device returned no upload address")
            from requests.auth import HTTPDigestAuth
            with open(path, "rb") as fh:
                resp = self.dev.http.post(url, data=fh, timeout=600,
                                          headers={"Content-Type": "application/octet-stream"},
                                          auth=HTTPDigestAuth(self.dev.username, self.dev.password)
                                          if self.dev.username else None)
            if resp.status_code >= 300:
                raise OnvifError("upload failed: HTTP %d" % resp.status_code)
            return get(r, "ExpectedDownTime", default="")

        self.run(work, lambda d: self.set_status("Firmware uploaded. Expected down time: %s" % (d or "unknown"), "ok"),
                 busy="Uploading firmware (do not power off the device)...")

    def support(self):
        def show(r):
            dlg = QDialog(self)
            dlg.setWindowTitle("Support information")
            dlg.resize(760, 520)
            lay = QVBoxLayout(dlg)
            txt = QPlainTextEdit(soap.text_of(get(r, "SupportInformation", "String")) or json.dumps(r, indent=2))
            txt.setReadOnly(True)
            txt.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
            lay.addWidget(txt)
            dlg.exec()

        self.run(lambda: self.dev.device("GetSystemSupportInformation"), show)


# ---------------------------------------------------------------- Network settings
class NetworkSection(Section):
    title = "Network settings"

    def build(self):
        form = self.scrolled_form()
        self.host_dhcp = QCheckBox("From DHCP")
        self.hostname = QLineEdit()
        r = QHBoxLayout(); r.addWidget(self.hostname, 1); r.addWidget(self.host_dhcp)
        form.addRow("Host name", r)

        form.addRow(group_label("IPv4"))
        self.nic = QComboBox()
        self.nic.currentIndexChanged.connect(self._show_nic)
        form.addRow("Interface", self.nic)
        self.mac = _ro()
        form.addRow("MAC address", self.mac)
        self.dhcp = QCheckBox("DHCP")
        self.dhcp.toggled.connect(lambda on: (self.ip.setEnabled(not on), self.prefix.setEnabled(not on)))
        form.addRow("", self.dhcp)
        self.ip = QLineEdit()
        form.addRow("IP address", self.ip)
        self.prefix = QSpinBox(); self.prefix.setRange(1, 32); self.prefix.setValue(24)
        form.addRow("Prefix length", self.prefix)
        self.gateway = QLineEdit()
        form.addRow("Default gateway", self.gateway)

        form.addRow(group_label("DNS"))
        self.dns_dhcp = QCheckBox("From DHCP")
        self.dns = QLineEdit()
        r = QHBoxLayout(); r.addWidget(self.dns, 1); r.addWidget(self.dns_dhcp)
        form.addRow("DNS servers", r)

        form.addRow(group_label("Protocols and ports"))
        self.proto = {}
        for name in ("HTTP", "HTTPS", "RTSP"):
            en = QCheckBox("Enabled")
            port = QSpinBox(); port.setRange(1, 65535)
            r = QHBoxLayout(); r.addWidget(port); r.addWidget(en); r.addStretch(1)
            form.addRow(name + " port", r)
            self.proto[name] = (en, port)

        form.addRow(group_label("Discovery"))
        self.zero = QCheckBox("Zero configuration (link-local address)")
        self.zero_addr = _ro()
        r = QHBoxLayout(); r.addWidget(self.zero); r.addWidget(self.zero_addr, 1)
        form.addRow("", r)
        self.discoverable = QCheckBox("Discoverable (answers WS-Discovery)")
        form.addRow("", self.discoverable)
        self.add_button("Refresh", self.load)
        self.add_button("Apply", self.apply, primary=True)
        self.state = None

    def load(self):
        dev = self.dev

        def work():
            s = {}
            for key, op, path in (("hostname", "GetHostname", "HostnameInformation"),
                                  ("nics", "GetNetworkInterfaces", "NetworkInterfaces"),
                                  ("gw", "GetNetworkDefaultGateway", "NetworkGateway"),
                                  ("dns", "GetDNS", "DNSInformation"),
                                  ("protocols", "GetNetworkProtocols", "NetworkProtocols"),
                                  ("zero", "GetZeroConfiguration", "ZeroConfiguration"),
                                  ("discovery", "GetDiscoveryMode", "DiscoveryMode")):
                try:
                    s[key] = get(dev.device(op), path)
                except OnvifError as e:
                    if e.not_authorized:
                        raise
                    s[key] = None
            return s

        self.run(work, self.show)

    def show(self, s):
        self.state = s
        h = s.get("hostname") or {}
        self.hostname.setText(h.get("Name", "") if isinstance(h, dict) else "")
        self.host_dhcp.setChecked(as_bool(h.get("FromDHCP")) if isinstance(h, dict) else False)
        self.nic.blockSignals(True)
        self.nic.clear()
        for n in aslist(s.get("nics")):
            self.nic.addItem(get(n, "Info", "Name", default=n.get("@token", "?")), n)
        self.nic.blockSignals(False)
        self._show_nic()
        gw = s.get("gw") or {}
        self.gateway.setText(", ".join(aslist(gw.get("IPv4Address"))) if isinstance(gw, dict) else "")
        self.gateway.setEnabled(s.get("gw") is not None)
        d = s.get("dns") or {}
        if isinstance(d, dict):
            self.dns_dhcp.setChecked(as_bool(d.get("FromDHCP")))
            hosts = aslist(d.get("DNSFromDHCP" if as_bool(d.get("FromDHCP")) else "DNSManual")) or aslist(d.get("DNSManual"))
            self.dns.setText(", ".join(_host_str(x) for x in hosts if isinstance(x, dict)))
        seen = set()
        for p in aslist(s.get("protocols")):
            if isinstance(p, dict) and p.get("Name") in self.proto:
                en, port = self.proto[p["Name"]]
                en.setChecked(as_bool(p.get("Enabled")))
                ports = aslist(p.get("Port"))
                if ports:
                    port.setValue(int(ports[0]))
                seen.add(p["Name"])
        for name, (en, port) in self.proto.items():
            en.setEnabled(name in seen)
            port.setEnabled(name in seen)
        z = s.get("zero")
        self.zero.setEnabled(isinstance(z, dict))
        if isinstance(z, dict):
            self.zero.setChecked(as_bool(z.get("Enabled")))
            self.zero_addr.setText(", ".join(aslist(z.get("Addresses"))))
        self.discoverable.setEnabled(s.get("discovery") is not None)
        self.discoverable.setChecked(s.get("discovery") == "Discoverable")

    def _show_nic(self):
        n = self.nic.currentData() or {}
        self.mac.setText(get(n, "Info", "HwAddress", default="") or "")
        cfg = get(n, "IPv4", "Config", default={}) or {}
        dhcp = as_bool(cfg.get("DHCP"))
        self.dhcp.setChecked(dhcp)
        addr = (aslist(cfg.get("FromDHCP")) if dhcp else aslist(cfg.get("Manual"))) \
            or aslist(cfg.get("Manual")) or aslist(cfg.get("FromDHCP"))
        if addr and isinstance(addr[0], dict):
            self.ip.setText(addr[0].get("Address", ""))
            try:
                self.prefix.setValue(int(addr[0].get("PrefixLength", 24)))
            except ValueError:
                pass
        self.ip.setEnabled(not dhcp)
        self.prefix.setEnabled(not dhcp)

    def apply(self):
        s = self.state
        if s is None:
            return
        steps = []  # (description, callable)
        dev = self.dev
        h = s.get("hostname") if isinstance(s.get("hostname"), dict) else {}
        if self.host_dhcp.isChecked() != as_bool(h.get("FromDHCP")):
            v = self.host_dhcp.isChecked()
            steps.append(("host name from DHCP = %s" % v, lambda: dev.device("SetHostnameFromDHCP", {"FromDHCP": v})))
        elif not self.host_dhcp.isChecked() and self.hostname.text().strip() != h.get("Name", ""):
            name = self.hostname.text().strip()
            steps.append(("host name -> %s" % name, lambda: dev.device("SetHostname", {"Name": name})))

        d = s.get("dns") if isinstance(s.get("dns"), dict) else None
        if d is not None:
            new_dns = [x.strip() for x in self.dns.text().replace(";", ",").split(",") if x.strip()]
            old_dns = [_host_str(x) for x in aslist(d.get("DNSManual")) if isinstance(x, dict)]
            dd = self.dns_dhcp.isChecked()
            if dd != as_bool(d.get("FromDHCP")) or (not dd and new_dns != old_dns):
                p = {"FromDHCP": dd}
                if not dd:
                    p["DNSManual"] = [_net_host(x) for x in new_dns]
                steps.append(("DNS", lambda: dev.device("SetDNS", p)))

        gw = s.get("gw") if isinstance(s.get("gw"), dict) else None
        if gw is not None:
            new_gw = [x.strip() for x in self.gateway.text().split(",") if x.strip()]
            if new_gw != aslist(gw.get("IPv4Address")) and new_gw:
                steps.append(("default gateway -> %s" % ", ".join(new_gw),
                              lambda: dev.device("SetNetworkDefaultGateway", {"IPv4Address": new_gw})))

        protos = []
        changed = False
        for p in aslist(s.get("protocols")):
            if not isinstance(p, dict):
                continue
            q = {"Name": p.get("Name"), "Enabled": as_bool(p.get("Enabled")), "Port": aslist(p.get("Port"))}
            if p.get("Name") in self.proto:
                en, port = self.proto[p["Name"]]
                old_port = int(q["Port"][0]) if q["Port"] else None
                if en.isChecked() != q["Enabled"] or (old_port is not None and port.value() != old_port):
                    changed = True
                q["Enabled"], q["Port"] = en.isChecked(), [port.value()]
            protos.append(q)
        if changed:
            steps.append(("protocol ports", lambda: dev.device("SetNetworkProtocols", {"NetworkProtocols": protos})))

        z = s.get("zero")
        if isinstance(z, dict) and self.zero.isChecked() != as_bool(z.get("Enabled")):
            zp = {"InterfaceToken": z.get("InterfaceToken"), "Enabled": self.zero.isChecked()}
            steps.append(("zero configuration", lambda: dev.device("SetZeroConfiguration", zp)))
        if s.get("discovery") is not None:
            mode = "Discoverable" if self.discoverable.isChecked() else "NonDiscoverable"
            if mode != s["discovery"]:
                steps.append(("discovery mode -> %s" % mode,
                              lambda: dev.device("SetDiscoveryMode", {"DiscoveryMode": mode})))

        n = self.nic.currentData()
        if n:
            cfg = get(n, "IPv4", "Config", default={}) or {}
            old_dhcp = as_bool(cfg.get("DHCP"))
            old = (aslist(cfg.get("Manual")) or [{}])[0]
            new_dhcp = self.dhcp.isChecked()
            ip, plen = self.ip.text().strip(), self.prefix.value()
            if new_dhcp != old_dhcp or (not new_dhcp and (ip != old.get("Address", "") or str(plen) != str(old.get("PrefixLength", "")))):
                ipv4 = {"Enabled": True, "DHCP": new_dhcp}
                if not new_dhcp:
                    ipv4["Manual"] = {"Address": ip, "PrefixLength": plen}
                    ipv4 = {"Enabled": True, "Manual": ipv4["Manual"], "DHCP": False}
                tok = n.get("@token")
                steps.append(("IPv4 address of %s (do this last: the device may move)" % tok,
                              lambda: dev.device("SetNetworkInterfaces",
                                                 {"InterfaceToken": tok, "NetworkInterface": {"IPv4": ipv4}})))
        if not steps:
            return self.set_status("Nothing changed")
        if not self.confirm("Apply these network changes to %s?\n\n- %s\n\nA wrong setting can make the "
                            "device unreachable, and other systems that use its address or ports "
                            "will have to be updated." % (dev.host, "\n- ".join(d for d, _ in steps)), danger=True):
            return

        def work():
            reboot = False
            for _desc, fn in steps:
                r = fn()
                if isinstance(r, dict) and as_bool(r.get("RebootNeeded")):
                    reboot = True
            return reboot

        self.run(work, lambda rb: (self.set_status(
            "Applied. The device reports that a reboot is needed." if rb else "Applied", "ok"),
            None if rb else self.load()), busy="Applying...")


# ---------------------------------------------------------------- User management
class UserDialog(QDialog):
    def __init__(self, parent, *, username: str = "", level: str = "User", new: bool = True):
        super().__init__(parent)
        self.setWindowTitle("Create user" if new else "Modify user")
        form = QFormLayout(self)
        self.name = QLineEdit(username)
        self.name.setReadOnly(not new)
        self.pw = QLineEdit(); self.pw.setEchoMode(QLineEdit.Password)
        self.pw2 = QLineEdit(); self.pw2.setEchoMode(QLineEdit.Password)
        if not new:
            self.pw.setPlaceholderText("leave empty to keep the password")
        self.level = QComboBox()
        self.level.addItems(["Administrator", "Operator", "User", "Anonymous"])
        self.level.setCurrentText(level if level in ("Administrator", "Operator", "User", "Anonymous") else "User")
        form.addRow("Name", self.name)
        form.addRow("Password", self.pw)
        form.addRow("Repeat password", self.pw2)
        form.addRow("Role", self.level)
        self.msg = QLabel(""); self.msg.setStyleSheet("color:#c0392b;")
        form.addRow(self.msg)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        form.addRow(bb)
        self.new = new

    def _ok(self):
        if not self.name.text().strip():
            return self.msg.setText("Name is required")
        if self.pw.text() != self.pw2.text():
            return self.msg.setText("Passwords do not match")
        if self.new and not self.pw.text():
            return self.msg.setText("Password is required")
        self.accept()

    def user(self) -> dict:
        u = {"Username": self.name.text().strip()}
        if self.pw.text():
            u["Password"] = self.pw.text()
        u["UserLevel"] = self.level.currentText()
        return u


class UsersSection(Section):
    title = "User management"

    def build(self):
        self.table = _table(["Name", "Role"])
        self.body.addWidget(self.table, 1)
        self.add_button("Create...", self.create)
        self.add_button("Modify...", self.modify)
        self.add_button("Delete", self.delete)

    def load(self):
        self.run(lambda: aslist(get(self.dev.device("GetUsers"), "User")), self.show)

    def show(self, users):
        self.table.setRowCount(0)
        for u in users:
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(u.get("Username", "")))
            self.table.setItem(r, 1, QTableWidgetItem(u.get("UserLevel", "")))
        self.table.resizeColumnsToContents()

    def _selected(self):
        r = self.table.currentRow()
        return None if r < 0 else (self.table.item(r, 0).text(), self.table.item(r, 1).text())

    def create(self):
        dlg = UserDialog(self)
        if dlg.exec():
            u = dlg.user()
            self.run(lambda: self.dev.device("CreateUsers", {"User": u}), lambda _: self.load(),
                     busy="Creating...", done="User created")

    def modify(self):
        sel = self._selected()
        if not sel:
            return
        dlg = UserDialog(self, username=sel[0], level=sel[1], new=False)
        if not dlg.exec():
            return
        u = dlg.user()
        own = sel[0] == (self.dev.username or "")
        if own and "Password" in u and not self.confirm(
                "You are changing the password of the account this program is logged in with (%s).\n"
                "Every other system that uses this account on the camera (NVR, Frigate, ...) "
                "must be updated too. Continue?" % sel[0], danger=True):
            return

        def work():
            self.dev.device("SetUser", {"User": u})
            if own and "Password" in u:
                self.dev.set_credentials(u["Username"], u["Password"])

        self.run(work, lambda _: (self.ctx.main.account_changed(self.dev) if own and "Password" in u else None,
                                  self.load()), busy="Saving...", done="User saved")

    def delete(self):
        sel = self._selected()
        if sel and self.confirm("Delete user '%s' from %s?" % (sel[0], self.dev.host), danger=True):
            self.run(lambda: self.dev.device("DeleteUsers", {"Username": sel[0]}), lambda _: self.load(),
                     busy="Deleting...", done="User deleted")


# ---------------------------------------------------------------- System log
class SystemLogSection(Section):
    title = "System log"

    def build(self):
        row = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItems(["System", "Access"])
        self.kind.currentIndexChanged.connect(self.load)
        row.addWidget(QLabel("Log type"))
        row.addWidget(self.kind)
        row.addStretch(1)
        self.body.addLayout(row)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.body.addWidget(self.text, 1)
        self.add_button("Refresh", self.load)
        self.add_button("Save...", self.save)

    def load(self):
        kind = self.kind.currentText()
        self.text.clear()
        self.run(lambda: self.dev.device("GetSystemLog", {"LogType": kind}),
                 lambda r: self.text.setPlainText(soap.text_of(get(r, "SystemLog", "String"))
                                                  or "(the device returned an empty log)"))

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save log", "%s-%s.log" % (self.dev.host, self.kind.currentText().lower()))
        if path:
            with open(path, "w") as f:
                f.write(self.text.toPlainText())


# ---------------------------------------------------------------- Relays / digital IO
class RelaysSection(Section):
    title = "Relays"

    def build(self):
        self.body.addWidget(group_label("Relay outputs"))
        self.table = _table(["Token", "Mode", "Idle state", "Delay", "", ""])
        self.body.addWidget(self.table, 2)
        self.body.addWidget(group_label("Digital inputs"))
        self.inputs = _table(["Token", "Idle state"])
        self.body.addWidget(self.inputs, 1)
        self.add_button("Refresh", self.load)

    def load(self):
        dev = self.dev

        def work():
            try:
                relays = aslist(get(dev.device("GetRelayOutputs"), "RelayOutputs"))
            except OnvifError as e:
                if e.not_authorized:
                    raise
                relays = aslist(get(dev.call("deviceio", "GetRelayOutputs"), "RelayOutputs")) if dev.has("deviceio") else []
            try:
                ins = aslist(get(dev.call("deviceio", "GetDigitalInputs"), "DigitalInputs")) if dev.has("deviceio") else []
            except OnvifError:
                ins = []
            return relays, ins

        self.run(work, self.show)

    def show(self, res):
        relays, ins = res
        self.table.setRowCount(0)
        for rl in relays:
            r = self.table.rowCount()
            self.table.insertRow(r)
            tok = rl.get("@token", "")
            p = rl.get("Properties") or {}
            for c, v in enumerate((tok, p.get("Mode", ""), p.get("IdleState", ""), p.get("DelayTime", ""))):
                self.table.setItem(r, c, QTableWidgetItem(str(v)))
            for c, state in ((4, "active"), (5, "inactive")):
                b = QPushButton(state.capitalize())
                b.clicked.connect(lambda _=False, t=tok, s=state: self.switch(t, s))
                self.table.setCellWidget(r, c, b)
        self.inputs.setRowCount(0)
        for i in ins:
            r = self.inputs.rowCount()
            self.inputs.insertRow(r)
            self.inputs.setItem(r, 0, QTableWidgetItem(i.get("@token", "")))
            self.inputs.setItem(r, 1, QTableWidgetItem(i.get("@IdleState", "")))
        if not relays and not ins:
            self.set_status("This device has no relay outputs or digital inputs.")

    def switch(self, token: str, state: str):
        self.run(lambda: self.dev.device("SetRelayOutputState", {"RelayOutputToken": token, "LogicalState": state}),
                 busy="Switching...", done="Relay %s -> %s" % (token, state))


# ---------------------------------------------------------------- Web page
class WebPageSection(Section):
    title = "Web page"

    def build(self):
        self.url = "http://%s/" % self.dev.host
        lab = QLabel("The device's own web interface opens in your browser:")
        self.body.addWidget(lab)
        self.link = _ro(self.url)
        self.body.addWidget(self.link)
        b = QPushButton("Open in browser")
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.link.text())))
        row = QHBoxLayout(); row.addWidget(b); row.addStretch(1)
        self.body.addLayout(row)
        self.body.addStretch(1)

    def load(self):
        def work():
            for p in aslist(get(self.dev.device("GetNetworkProtocols"), "NetworkProtocols")):
                if isinstance(p, dict) and p.get("Name") == "HTTP" and as_bool(p.get("Enabled")):
                    port = (aslist(p.get("Port")) or ["80"])[0]
                    return "http://%s%s/" % (self.dev.host, "" if str(port) == "80" else ":%s" % port)
            return self.url

        self.run(work, self.link.setText, fail=lambda e: self.set_status(""))


# ---------------------------------------------------------------- Events
class EventsSection(Section):
    title = "Events"

    def build(self):
        tabs = QTabWidget()
        live = QWidget()
        lay = QVBoxLayout(live)
        row = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("show only rows containing...")
        self.filter.textChanged.connect(self._apply_filter)
        row.addWidget(self.filter, 1)
        self.toggle = QPushButton("Stop")
        self.toggle.clicked.connect(self._toggle)
        row.addWidget(self.toggle)
        clear = QPushButton("Clear")
        clear.clicked.connect(lambda: self.table.setRowCount(0))
        row.addWidget(clear)
        lay.addLayout(row)
        self.table = _table(["Time", "Topic", "Source", "Data", "Op"])
        self.table.setColumnWidth(0, 160)
        self.table.setColumnWidth(1, 330)
        self.table.setColumnWidth(2, 220)
        self.table.setColumnWidth(3, 220)
        lay.addWidget(self.table, 1)
        tabs.addTab(live, "Live events")
        self.topics = DataTree()
        tabs.addTab(self.topics, "Supported topics")
        self.body.addWidget(tabs, 1)
        self.pp = None
        self.running = False
        self.pulling = False
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self._pull)

    def load(self):
        self._subscribe()
        run_async(lambda: self.dev.events("GetEventProperties"),
                  lambda r, e: self._alive and self.topics.show_data(get(r, "TopicSet", default=r) if not e else {"error": str(e)}, 4))

    def _subscribe(self):
        def ok(pp):
            self.pp = pp
            if not self._alive:
                return run_async(pp.close, lambda *_: None)
            self.running = True
            self.toggle.setText("Stop")
            self.set_status("Subscribed (PullPoint). Waiting for events...", "ok")
            run_async(pp.sync, lambda *_: None)
            self.timer.start()

        self.run(self.dev.pull_point, ok, busy="Subscribing...")

    def _toggle(self):
        if self.running:
            self._unsubscribe()
            self.toggle.setText("Start")
            self.set_status("Stopped")
        else:
            self._subscribe()

    def _unsubscribe(self):
        self.running = False
        self.timer.stop()
        pp, self.pp = self.pp, None
        if pp is not None:
            run_async(pp.close, lambda *_: None)

    def _pull(self):
        if self.pulling or not self.running or self.pp is None:
            return
        self.pulling = True
        pp = self.pp

        def got(events, err):
            self.pulling = False
            if not self._alive or pp is not self.pp:
                return
            if err:
                self.timer.stop()
                self.running = False
                self.toggle.setText("Start")
                return self.set_status("Subscription lost: %s" % err, "error")
            for ev in events:
                self._add(ev)

        run_async(lambda: pp.pull(3), got)

    def _add(self, ev: dict):
        r = self.table.rowCount()
        if r > 2000:
            self.table.removeRow(0)
            r -= 1
        self.table.insertRow(r)
        kv = lambda d: "  ".join("%s=%s" % (k, v if not isinstance(v, dict) else "{...}") for k, v in d.items())
        for c, v in enumerate((ev["time"], ev["topic"], kv({**ev["source"], **ev["key"]}), kv(ev["data"]), ev["operation"])):
            self.table.setItem(r, c, QTableWidgetItem(v))
        self._filter_row(r)
        self.table.scrollToBottom()

    def _filter_row(self, r: int):
        needle = self.filter.text().lower()
        text = " ".join(self.table.item(r, c).text() for c in range(self.table.columnCount()) if self.table.item(r, c)).lower()
        self.table.setRowHidden(r, bool(needle) and needle not in text)

    def _apply_filter(self):
        for r in range(self.table.rowCount()):
            self._filter_row(r)

    def stop(self):
        super().stop()
        self._unsubscribe()


# ---------------------------------------------------------------- ONVIF explorer
COMMON_OPS = {
    "device": ["GetDeviceInformation", "GetCapabilities", "GetServices", "GetServiceCapabilities", "GetScopes",
               "GetSystemDateAndTime", "GetNetworkInterfaces", "GetNetworkProtocols", "GetDNS", "GetNTP",
               "GetHostname", "GetUsers", "GetRelayOutputs", "GetSystemLog", "GetCertificates", "GetAccessPolicy"],
    "media": ["GetProfiles", "GetVideoSources", "GetVideoSourceConfigurations", "GetVideoEncoderConfigurations",
              "GetVideoEncoderConfigurationOptions", "GetAudioSources", "GetAudioEncoderConfigurations",
              "GetMetadataConfigurations", "GetVideoAnalyticsConfigurations", "GetStreamUri", "GetSnapshotUri",
              "GetOSDs", "GetServiceCapabilities"],
    "media2": ["GetProfiles", "GetVideoEncoderConfigurations", "GetVideoEncoderConfigurationOptions", "GetStreamUri"],
    "imaging": ["GetImagingSettings", "GetOptions", "GetMoveOptions", "GetStatus", "GetServiceCapabilities"],
    "ptz": ["GetNodes", "GetConfigurations", "GetConfigurationOptions", "GetStatus", "GetPresets", "GetServiceCapabilities"],
    "events": ["GetEventProperties", "GetServiceCapabilities"],
    "analytics": ["GetSupportedAnalyticsModules", "GetAnalyticsModules", "GetSupportedRules", "GetRules"],
    "deviceio": ["GetDigitalInputs", "GetRelayOutputs", "GetVideoSources", "GetAudioSources", "GetServiceCapabilities"],
    "recording": ["GetRecordings", "GetRecordingJobs"], "search": ["GetRecordingSummary"],
    "replay": ["GetReplayUri"], "receiver": ["GetReceivers"],
}


class ExplorerSection(Section):
    title = "ONVIF explorer"

    def build(self):
        row = QHBoxLayout()
        self.service = QComboBox()
        self.service.addItems(sorted(SERVICES))
        self.service.setCurrentText("device")
        self.service.currentTextChanged.connect(self._ops)
        self.op = QComboBox()
        self.op.setEditable(True)
        self.op.setMinimumWidth(280)
        send = QPushButton("Send")
        send.clicked.connect(self.send)
        row.addWidget(QLabel("Service")); row.addWidget(self.service)
        row.addWidget(QLabel("Operation")); row.addWidget(self.op, 1)
        row.addWidget(send)
        self.body.addLayout(row)
        self.params = QPlainTextEdit()
        self.params.setPlaceholderText('Parameters as JSON, e.g. {"ProfileToken": "%s"}   (empty = none)'
                                       % (self.ctx.profile_token or "profile_1"))
        self.params.setMaximumHeight(90)
        self.params.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.body.addWidget(self.params)
        split = QSplitter(Qt.Vertical)
        self.tree = DataTree()
        self.xml = QPlainTextEdit()
        self.xml.setReadOnly(True)
        self.xml.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        split.addWidget(self.tree)
        split.addWidget(self.xml)
        self.body.addWidget(split, 1)
        self._ops()

    def _ops(self):
        self.op.clear()
        self.op.addItems(COMMON_OPS.get(self.service.currentText(), []))

    def load(self):
        self.set_status("Any ONVIF operation can be sent here. Set... operations change the device.")

    def send(self):
        svc, op = self.service.currentText(), self.op.currentText().strip()
        raw = self.params.toPlainText().strip()
        try:
            params = json.loads(raw) if raw else None
        except ValueError as e:
            return self.set_status("Parameters are not valid JSON: %s" % e, "error")
        if not op:
            return
        if not op.startswith("Get") and not self.confirm(
                "'%s' is not a read operation and may change %s. Send it?" % (op, self.dev.host), danger=True):
            return

        def show(res):
            parsed, raw_xml = res
            self.tree.show_data(parsed if isinstance(parsed, (dict, list)) else {op + "Response": parsed}, 3)
            self.xml.setPlainText(soap.pretty(raw_xml))

        self.run(lambda: self.dev.call(svc, op, params, want_xml=True), show, busy="Sending %s..." % op, done="OK")
