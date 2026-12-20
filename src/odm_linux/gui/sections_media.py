"""Channel (NVT) sections: Live video, Video streaming, Imaging settings,
Profiles, PTZ control, Analytics / Rules."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QGridLayout,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QSlider, QSpinBox, QSplitter,
                               QTabWidget, QVBoxLayout, QWidget)

from ..onvif.client import OnvifError
from ..onvif.soap import as_bool, aslist, get
from .common import DataTree, Section, VideoPane, group_label, run_async


def _num(v, default=0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- Live video
class LiveVideoSection(Section):
    title = "Live video"

    def build(self):
        self.pane = VideoPane()
        self.pane.info.connect(lambda t: self.set_status(t))
        self.body.addWidget(self.pane, 1)
        row = QHBoxLayout()
        self.uri = QLineEdit()
        self.uri.setReadOnly(True)
        row.addWidget(QLabel("Stream URI"))
        row.addWidget(self.uri, 1)
        copy_btn = QPushButton("Copy")
        copy_btn.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.uri.text()))
        row.addWidget(copy_btn)
        self.body.addLayout(row)
        self.snap_mode = QCheckBox("Snapshot mode (no RTSP)")
        self.snap_mode.toggled.connect(lambda _: self.load())
        self.buttons.insertWidget(0, self.snap_mode)
        self.add_button("Save snapshot...", self.save_snapshot)
        self.add_button("Restart", self.load)

    def load(self):
        tok = self.ctx.profile_token
        if not tok:
            return self.set_status("This device has no media profile.", "error")
        self.pane.play(self.dev, tok, prefer_snapshots=self.snap_mode.isChecked())
        # shown without credentials on purpose
        run_async(lambda: self.dev._fix_host(self.dev.stream_uri(tok)),
                  lambda uri, err: self._alive and self.uri.setText(uri or ""))

    def save_snapshot(self):
        tok = self.ctx.profile_token
        path, _ = QFileDialog.getSaveFileName(self, "Save snapshot", "%s.jpg" % self.dev.host, "JPEG (*.jpg)")
        if not path:
            return

        def work():
            data = self.dev.snapshot(tok)
            with open(path, "wb") as f:
                f.write(data)
            return len(data)

        self.run(work, lambda n: self.set_status("Saved %d bytes to %s" % (n, path), "ok"), busy="Downloading snapshot...")

    def stop(self):
        super().stop()
        self.pane.stop()


# ---------------------------------------------------------------- Video streaming
class VideoStreamingSection(Section):
    title = "Video streaming"

    def build(self):
        form = self.scrolled_form()
        self.cfg_name = QLineEdit(); self.cfg_name.setReadOnly(True)
        form.addRow("Encoder configuration", self.cfg_name)
        self.encoding = QComboBox()
        self.encoding.currentTextChanged.connect(self._encoding_changed)
        form.addRow("Encoder", self.encoding)
        self.resolution = QComboBox()
        form.addRow("Resolution", self.resolution)
        self.fps = QSpinBox(); self.fps.setRange(1, 240)
        form.addRow("Frame rate (fps)", self.fps)
        self.bitrate = QSpinBox(); self.bitrate.setRange(0, 1000000); self.bitrate.setSuffix(" kbps")
        form.addRow("Bitrate limit", self.bitrate)
        self.interval = QSpinBox(); self.interval.setRange(0, 1000)
        form.addRow("Encoding interval", self.interval)
        self.quality = QDoubleSpinBox(); self.quality.setRange(0, 100); self.quality.setDecimals(1)
        form.addRow("Quality", self.quality)
        self.gov = QSpinBox(); self.gov.setRange(0, 100000)
        form.addRow("GOV length", self.gov)
        self.h264_profile = QComboBox()
        form.addRow("H.264 profile", self.h264_profile)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        form.addRow("", self.note)
        self.add_button("Refresh", self.load)
        self.add_button("Apply", self.apply, primary=True)
        self.cfg = None
        self.opts = {}

    def load(self):
        dev, ptok = self.dev, self.ctx.profile_token

        def work():
            prof = get(dev.media("GetProfile", {"ProfileToken": ptok}), "Profile", default={}) or {}
            cfg = prof.get("VideoEncoderConfiguration")
            if not isinstance(cfg, dict):
                raise OnvifError("the selected profile has no video encoder configuration")
            try:
                opts = get(dev.media("GetVideoEncoderConfigurationOptions",
                                     {"ConfigurationToken": cfg.get("@token"), "ProfileToken": ptok}),
                           "Options", default={}) or {}
            except OnvifError:
                opts = {}
            return cfg, opts

        self.run(work, self.show)

    def show(self, res):
        self.cfg, self.opts = res
        c = self.cfg
        self.cfg_name.setText("%s (%s)" % (c.get("Name", ""), c.get("@token", "")))
        encs = [e for e in ("JPEG", "MPEG4", "H264") if isinstance(self.opts.get(e), dict)] or [c.get("Encoding", "H264")]
        if c.get("Encoding") and c["Encoding"] not in encs:
            encs.append(c["Encoding"])
        self.encoding.blockSignals(True)
        self.encoding.clear()
        self.encoding.addItems(encs)
        self.encoding.setCurrentText(c.get("Encoding", encs[0]))
        self.encoding.blockSignals(False)
        self._encoding_changed()
        rc = c.get("RateControl") or {}
        self.fps.setValue(int(_num(rc.get("FrameRateLimit"), 25)))
        self.bitrate.setValue(int(_num(rc.get("BitrateLimit"), 0)))
        self.interval.setValue(int(_num(rc.get("EncodingInterval"), 1)))
        self.quality.setValue(_num(c.get("Quality"), 0))
        qr = self.opts.get("QualityRange") or {}
        if qr:
            self.quality.setRange(_num(qr.get("Min"), 0), _num(qr.get("Max"), 100))
        for w in (self.fps, self.bitrate, self.interval):
            w.setEnabled(bool(rc))

    def _encoding_changed(self):
        enc = self.encoding.currentText()
        c = self.cfg or {}
        o = self.opts.get(enc) or {}
        cur = "%sx%s" % (get(c, "Resolution", "Width", default="?"), get(c, "Resolution", "Height", default="?"))
        res = ["%sx%s" % (r.get("Width"), r.get("Height")) for r in aslist(o.get("ResolutionsAvailable")) if isinstance(r, dict)]
        if cur not in res:
            res.insert(0, cur)
        self.resolution.clear()
        self.resolution.addItems(res)
        self.resolution.setCurrentText(cur)
        fr = o.get("FrameRateRange") or {}
        if fr:
            self.fps.setRange(int(_num(fr.get("Min"), 1)), max(int(_num(fr.get("Max"), 30)), 1))
        ir = o.get("EncodingIntervalRange") or {}
        if ir:
            self.interval.setRange(int(_num(ir.get("Min"), 0)), int(_num(ir.get("Max"), 100)))
        section = c.get(enc) if isinstance(c.get(enc), dict) else {}
        has_gov = enc in ("H264", "MPEG4")
        self.gov.setEnabled(has_gov)
        self.h264_profile.setEnabled(has_gov)
        gr = o.get("GovLengthRange") or {}
        if gr:
            self.gov.setRange(int(_num(gr.get("Min"), 0)), int(_num(gr.get("Max"), 100000)))
        self.gov.setValue(int(_num(section.get("GovLength"), 0)))
        key = "H264Profile" if enc == "H264" else "Mpeg4Profile"
        profs = aslist(o.get(key + "sSupported")) or ([section.get(key)] if section.get(key) else [])
        self.h264_profile.clear()
        self.h264_profile.addItems([p for p in profs if p])
        if section.get(key):
            self.h264_profile.setCurrentText(section[key])
        notes = []
        if fr:
            notes.append("fps %s-%s" % (fr.get("Min"), fr.get("Max")))
        ext = get(self.opts, "Extension", enc, "BitrateRange") or {}
        if ext:
            notes.append("bitrate %s-%s kbps" % (ext.get("Min"), ext.get("Max")))
            self.bitrate.setRange(int(_num(ext.get("Min"), 0)), int(_num(ext.get("Max"), 1000000)))
        self.note.setText("Device limits: " + ", ".join(notes) if notes else "")

    def apply(self):
        if self.cfg is None:
            return
        c = copy.deepcopy(self.cfg)
        enc = self.encoding.currentText()
        c["Encoding"] = enc
        try:
            w, h = self.resolution.currentText().split("x")
            c["Resolution"] = {"Width": int(w), "Height": int(h)}
        except ValueError:
            pass
        c["Quality"] = self.quality.value()
        if isinstance(c.get("RateControl"), dict):
            c["RateControl"] = {"FrameRateLimit": self.fps.value(), "EncodingInterval": self.interval.value(),
                                "BitrateLimit": self.bitrate.value()}
        for other in ("MPEG4", "H264"):
            if other != enc:
                c.pop(other, None)
        if enc in ("H264", "MPEG4"):
            key = "H264Profile" if enc == "H264" else "Mpeg4Profile"
            sec = {"GovLength": self.gov.value()}
            if self.h264_profile.currentText():
                sec[key] = self.h264_profile.currentText()
            c[enc] = sec
        # schema order: Name UseCount Encoding Resolution Quality RateControl MPEG4 H264 Multicast SessionTimeout
        order = ["@token", "Name", "UseCount", "Encoding", "Resolution", "Quality", "RateControl",
                 "MPEG4", "H264", "Multicast", "SessionTimeout"]
        c = {k: c[k] for k in order if k in c}
        if not self.confirm("Change the video encoder of %s (profile %s)?\n\nRecorders and other consumers of "
                            "this stream (NVR, Frigate, go2rtc...) may need to reconnect or be reconfigured."
                            % (self.dev.host, self.ctx.profile_token), danger=True):
            return
        self.run(lambda: self.dev.media("SetVideoEncoderConfiguration", {"Configuration": c, "ForcePersistence": True}),
                 lambda _: (self.ctx.main.refresh_card(), self.load()), busy="Applying...", done="Applied")


# ---------------------------------------------------------------- Imaging settings
class ImagingSection(Section):
    title = "Imaging settings"
    SLIDERS = (("Brightness", "Brightness"), ("ColorSaturation", "Color saturation"),
               ("Contrast", "Contrast"), ("Sharpness", "Sharpness"))

    def build(self):
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        self.form_host = QVBoxLayout(left)
        grid = QGridLayout()
        self.sliders = {}
        for row, (key, label) in enumerate(self.SLIDERS):
            s = QSlider(Qt.Horizontal)
            val = QLabel("-")
            val.setMinimumWidth(48)
            s.valueChanged.connect(lambda v, lab=val: lab.setText(str(v)))
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(s, row, 1)
            grid.addWidget(val, row, 2)
            self.sliders[key] = s
        base = len(self.SLIDERS)
        self.ircut = QComboBox()
        grid.addWidget(QLabel("IR cut filter"), base, 0); grid.addWidget(self.ircut, base, 1)
        self.blc = QComboBox()
        grid.addWidget(QLabel("Backlight compensation"), base + 1, 0); grid.addWidget(self.blc, base + 1, 1)
        self.wdr = QComboBox()
        grid.addWidget(QLabel("Wide dynamic range"), base + 2, 0); grid.addWidget(self.wdr, base + 2, 1)
        self.exposure = QComboBox()
        grid.addWidget(QLabel("Exposure"), base + 3, 0); grid.addWidget(self.exposure, base + 3, 1)
        self.wb = QComboBox()
        grid.addWidget(QLabel("White balance"), base + 4, 0); grid.addWidget(self.wb, base + 4, 1)
        grid.setColumnStretch(1, 1)
        self.form_host.addLayout(grid)
        self.form_host.addStretch(1)
        split.addWidget(left)
        self.pane = VideoPane()
        split.addWidget(self.pane)
        split.setStretchFactor(1, 1)
        self.body.addWidget(split, 1)
        self.add_button("Refresh", self.load)
        self.add_button("Apply", self.apply, primary=True)
        self.settings = None
        self.source = ""

    def load(self):
        dev = self.dev
        prof = self.ctx.profile or {}
        self.source = get(prof, "VideoSourceConfiguration", "SourceToken", default="") or ""
        if self.ctx.profile_token:
            self.pane.play(dev, self.ctx.profile_token, prefer_snapshots=True)

        def work():
            src = self.source
            if not src:
                srcs = aslist(get(dev.media("GetVideoSources"), "VideoSources"))
                src = srcs[0].get("@token", "") if srcs else ""
            s = get(dev.imaging("GetImagingSettings", {"VideoSourceToken": src}), "ImagingSettings", default={}) or {}
            try:
                o = get(dev.imaging("GetOptions", {"VideoSourceToken": src}), "ImagingOptions", default={}) or {}
            except OnvifError:
                o = {}
            return src, s, o

        self.run(work, self.show)

    def _combo(self, combo: QComboBox, current, options, enabled: bool):
        combo.clear()
        opts = [o for o in options if o]
        if current and current not in opts:
            opts.insert(0, current)
        combo.addItems(opts)
        if current:
            combo.setCurrentText(current)
        combo.setEnabled(enabled and bool(opts))

    def show(self, res):
        self.source, s, o = res
        self.settings = s
        for key, slider in self.sliders.items():
            present = key in s
            rng = o.get(key) or {}
            slider.blockSignals(False)
            slider.setRange(int(_num(rng.get("Min"), 0)), int(_num(rng.get("Max"), 100)))
            slider.setEnabled(present)
            if present:
                slider.setValue(int(round(_num(s.get(key)))))
        self._combo(self.ircut, s.get("IrCutFilter"), aslist(o.get("IrCutFilterModes")), "IrCutFilter" in s)
        self._combo(self.blc, get(s, "BacklightCompensation", "Mode"),
                    aslist(get(o, "BacklightCompensation", "Mode")), "BacklightCompensation" in s)
        self._combo(self.wdr, get(s, "WideDynamicRange", "Mode"),
                    aslist(get(o, "WideDynamicRange", "Mode")), "WideDynamicRange" in s)
        self._combo(self.exposure, get(s, "Exposure", "Mode"), aslist(get(o, "Exposure", "Mode")), "Exposure" in s)
        self._combo(self.wb, get(s, "WhiteBalance", "Mode"), aslist(get(o, "WhiteBalance", "Mode")), "WhiteBalance" in s)

    def apply(self):
        if self.settings is None:
            return
        s = copy.deepcopy(self.settings)
        for key, slider in self.sliders.items():
            if key in s:
                s[key] = slider.value()
        if "IrCutFilter" in s and self.ircut.currentText():
            s["IrCutFilter"] = self.ircut.currentText()
        for key, combo in (("BacklightCompensation", self.blc), ("WideDynamicRange", self.wdr),
                           ("Exposure", self.exposure), ("WhiteBalance", self.wb)):
            if isinstance(s.get(key), dict) and combo.currentText():
                s[key]["Mode"] = combo.currentText()
        src = self.source
        self.run(lambda: self.dev.imaging("SetImagingSettings", {"VideoSourceToken": src, "ImagingSettings": s,
                                                                 "ForcePersistence": True}),
                 lambda _: self.load(), busy="Applying...", done="Applied")

    def stop(self):
        super().stop()
        self.pane.stop()


# ---------------------------------------------------------------- Profiles
class ProfilesSection(Section):
    title = "Profiles"

    def build(self):
        split = QSplitter(Qt.Horizontal)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._select)
        split.addWidget(self.list)
        self.tree = DataTree()
        split.addWidget(self.tree)
        split.setStretchFactor(1, 1)
        self.body.addWidget(split, 1)
        self.add_button("Refresh", self.load)
        self.add_button("Create...", self.create)
        self.add_button("Delete", self.delete)
        self.add_button("Use this profile", self.use, primary=True)

    def load(self):
        self.run(self.dev.profiles, self.show)

    def show(self, profiles):
        self.list.clear()
        for p in profiles:
            ve = p.get("VideoEncoderConfiguration") or {}
            text = "%s\n%s %sx%s" % (p.get("Name", p.get("@token", "")), ve.get("Encoding", "no video"),
                                    get(ve, "Resolution", "Width", default="-"), get(ve, "Resolution", "Height", default="-"))
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, p)
            self.list.addItem(it)
            if p.get("@token") == self.ctx.profile_token:
                self.list.setCurrentItem(it)
        if self.list.currentRow() < 0 and self.list.count():
            self.list.setCurrentRow(0)

    def _select(self, item, _prev=None):
        if item:
            self.tree.show_data(item.data(Qt.UserRole), 2)

    def _current(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def use(self):
        p = self._current()
        if p:
            self.ctx.main.select_profile(p.get("@token", ""))

    def create(self):
        name, ok = QInputDialog.getText(self, "Create profile", "Profile name:")
        if ok and name.strip():
            self.run(lambda: self.dev.media("CreateProfile", {"Name": name.strip()}),
                     lambda _: (self.ctx.main.refresh_card(), self.load()), busy="Creating...", done="Profile created")

    def delete(self):
        p = self._current()
        if not p:
            return
        if as_bool(p.get("@fixed")):
            return self.set_status("This profile is fixed and cannot be deleted.", "error")
        if self.confirm("Delete profile '%s' from %s?\nAnything that streams this profile will stop working."
                        % (p.get("Name", p.get("@token")), self.dev.host), danger=True):
            tok = p.get("@token")
            self.run(lambda: self.dev.media("DeleteProfile", {"ProfileToken": tok}),
                     lambda _: (self.ctx.main.refresh_card(), self.load()), busy="Deleting...", done="Profile deleted")


# ---------------------------------------------------------------- PTZ
class PtzSection(Section):
    title = "PTZ control"

    def build(self):
        split = QSplitter(Qt.Horizontal)
        self.pane = VideoPane()
        split.addWidget(self.pane)
        right = QWidget()
        lay = QVBoxLayout(right)
        pad = QGridLayout()
        for text, r, c, vec in (("↖", 0, 0, (-1, 1, 0)), ("↑", 0, 1, (0, 1, 0)), ("↗", 0, 2, (1, 1, 0)),
                                ("←", 1, 0, (-1, 0, 0)), ("→", 1, 2, (1, 0, 0)),
                                ("↙", 2, 0, (-1, -1, 0)), ("↓", 2, 1, (0, -1, 0)), ("↘", 2, 2, (1, -1, 0))):
            pad.addWidget(self._move_button(text, vec), r, c)
        home = QPushButton("⌂")
        home.setToolTip("Go to home position")
        home.setFixedSize(46, 46)
        home.clicked.connect(lambda: self._ptz("GotoHomePosition", {}))
        pad.addWidget(home, 1, 1)
        pad.addWidget(self._move_button("Zoom +", (0, 0, 1), wide=True), 0, 3)
        pad.addWidget(self._move_button("Zoom −", (0, 0, -1), wide=True), 2, 3)
        lay.addLayout(pad)
        row = QHBoxLayout()
        row.addWidget(QLabel("Speed"))
        self.speed = QSlider(Qt.Horizontal)
        self.speed.setRange(1, 10)
        self.speed.setValue(5)
        row.addWidget(self.speed, 1)
        lay.addLayout(row)
        self.pos = QLabel("")
        lay.addWidget(self.pos)
        lay.addWidget(group_label("Presets"))
        self.presets = QListWidget()
        self.presets.itemDoubleClicked.connect(lambda _: self.goto())
        lay.addWidget(self.presets, 1)
        row = QHBoxLayout()
        for text, slot in (("Go to", self.goto), ("Save current...", self.save), ("Remove", self.remove)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        lay.addLayout(row)
        b = QPushButton("Set current position as home")
        b.clicked.connect(self.set_home)
        lay.addWidget(b)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        self.body.addWidget(split, 1)
        self.add_button("Refresh", self.load)

    def _move_button(self, text, vec, wide=False) -> QPushButton:
        b = QPushButton(text)
        b.setFixedSize(84 if wide else 46, 46)
        b.setAutoRepeat(False)
        b.pressed.connect(lambda v=vec: self.move(v))
        b.released.connect(self.halt)
        return b

    def _ptz(self, op, params, ok=None, busy="", done=""):
        p = {"ProfileToken": self.ctx.profile_token, **params}
        self.run(lambda: self.dev.ptz(op, p), ok, busy=busy, done=done)

    def load(self):
        tok = self.ctx.profile_token
        if not tok:
            return self.set_status("This device has no media profile.", "error")
        self.pane.play(self.dev, tok)
        if not (self.ctx.profile or {}).get("PTZConfiguration"):
            self.set_status("The selected profile has no PTZ configuration; the camera may ignore these commands.")
        self.refresh_presets()
        self.refresh_status()

    def refresh_presets(self):
        tok = self.ctx.profile_token

        def got(res, err):
            if not self._alive:
                return
            self.presets.clear()
            if err:
                return self.set_status("Presets: %s" % err, "error")
            for p in aslist(get(res, "Preset")):
                it = QListWidgetItem("%s  (%s)" % (p.get("Name") or "(unnamed)", p.get("@token", "")))
                it.setData(Qt.UserRole, p.get("@token", ""))
                self.presets.addItem(it)

        run_async(lambda: self.dev.ptz("GetPresets", {"ProfileToken": tok}), got)

    def refresh_status(self):
        tok = self.ctx.profile_token

        def got(res, err):
            if not self._alive or err:
                return
            pt = get(res, "PTZStatus", "Position", "PanTilt", default={}) or {}
            z = get(res, "PTZStatus", "Position", "Zoom", default={}) or {}
            self.pos.setText("Position: pan %s  tilt %s  zoom %s" % (pt.get("@x", "-"), pt.get("@y", "-"), z.get("@x", "-")))

        run_async(lambda: self.dev.ptz("GetStatus", {"ProfileToken": tok}), got)

    def move(self, vec):
        s = self.speed.value() / 10.0
        vel = {}
        if vec[0] or vec[1]:
            vel["PanTilt"] = {"@x": vec[0] * s, "@y": vec[1] * s}
        if vec[2]:
            vel["Zoom"] = {"@x": vec[2] * s}
        self._ptz("ContinuousMove", {"Velocity": vel}, busy="Moving...")

    def halt(self):
        self._ptz("Stop", {"PanTilt": True, "Zoom": True}, lambda _: self.refresh_status())

    def _preset(self):
        it = self.presets.currentItem()
        return it.data(Qt.UserRole) if it else None

    def goto(self):
        tok = self._preset()
        if tok is not None:
            self._ptz("GotoPreset", {"PresetToken": tok}, lambda _: self.refresh_status(), busy="Moving to preset...")

    def save(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Name for the current position:")
        if ok and name.strip():
            self._ptz("SetPreset", {"PresetName": name.strip()}, lambda _: self.refresh_presets(),
                      busy="Saving preset...", done="Preset saved")

    def remove(self):
        tok = self._preset()
        if tok is not None and self.confirm("Remove the selected preset?"):
            self._ptz("RemovePreset", {"PresetToken": tok}, lambda _: self.refresh_presets(),
                      busy="Removing...", done="Preset removed")

    def set_home(self):
        if self.confirm("Store the current position as the home position?"):
            self._ptz("SetHomePosition", {}, busy="Saving...", done="Home position saved")

    def stop(self):
        super().stop()
        self.pane.stop()


# ---------------------------------------------------------------- Analytics / rules (read-only)
class AnalyticsSection(Section):
    title = "Analytics and rules"

    def build(self):
        self.tabs = QTabWidget()
        self.trees = {}
        for key, label in (("modules", "Analytics modules"), ("rules", "Rules"),
                           ("supported_modules", "Supported modules"), ("supported_rules", "Supported rules"),
                           ("metadata", "Metadata configuration")):
            self.trees[key] = DataTree()
            self.tabs.addTab(self.trees[key], label)
        self.body.addWidget(self.tabs, 1)
        self.add_button("Refresh", self.load)

    def load(self):
        dev = self.dev
        prof = self.ctx.profile or {}
        vac = get(prof, "VideoAnalyticsConfiguration", "@token", default="")

        def work():
            out = {}
            token = vac
            if not token and dev.has("media"):
                try:
                    cfgs = aslist(get(dev.media("GetVideoAnalyticsConfigurations"), "Configurations"))
                    token = cfgs[0].get("@token", "") if cfgs else ""
                except OnvifError:
                    token = ""
            for key, op in (("modules", "GetAnalyticsModules"), ("rules", "GetRules"),
                            ("supported_modules", "GetSupportedAnalyticsModules"), ("supported_rules", "GetSupportedRules")):
                try:
                    out[key] = dev.call("analytics", op, {"ConfigurationToken": token}) if token \
                        else {"info": "the profile has no video analytics configuration"}
                except OnvifError as e:
                    out[key] = {"error": str(e)}
            out["metadata"] = prof.get("MetadataConfiguration") or {"info": "the profile has no metadata configuration"}
            return out

        self.run(work, lambda out: [self.trees[k].show_data(v if isinstance(v, (dict, list)) else {"value": v}, 3)
                                    for k, v in out.items()])
