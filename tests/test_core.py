import xml.etree.ElementTree as ET

from odm_linux.onvif import soap
from odm_linux.onvif.client import OnvifDevice, _fault, normalize_xaddr, parse_notification
from odm_linux.onvif.discovery import _parse, expand_targets, scope_value


def test_normalize_xaddr():
    assert normalize_xaddr("192.168.0.5") == "http://192.168.0.5/onvif/device_service"
    assert normalize_xaddr("192.168.0.5:8000") == "http://192.168.0.5:8000/onvif/device_service"
    assert normalize_xaddr("https://cam/onvif/dev") == "https://cam/onvif/dev"


def test_build_namespaces_and_roundtrip():
    root = ET.Element("r")
    soap.build(root, "Velocity", {"PanTilt": {"@x": 0.5, "@y": -1}, "Zoom": {"@x": 1}}, "tptz")
    v = root[0]
    assert v.tag == soap.q("tptz", "Velocity")           # top level: service namespace
    assert v[0].tag == soap.q("tt", "PanTilt")            # below: schema namespace
    assert v[0].get("x") == "0.5"
    assert soap.parse(v) == {"PanTilt": {"@x": "0.5", "@y": "-1"}, "Zoom": {"@x": "1"}}


def test_build_list_bool_none_prefix():
    root = ET.Element("r")
    soap.build(root, "Scopes", ["a", "b"], "tds")
    soap.build(root, "FromDHCP", False, "tds")
    soap.build(root, "Skip", None, "tds")
    soap.build(root, "wsnt:TerminationTime", "PT60S", "tev")
    assert [soap.local(c.tag) for c in root] == ["Scopes", "Scopes", "FromDHCP", "TerminationTime"]
    assert root[2].text == "false"
    assert root[3].tag == soap.q("wsnt", "TerminationTime")


def test_parse_repeats_become_lists():
    el = ET.fromstring("<a><b>1</b><b>2</b><c x='y'>t</c><d/></a>")
    assert soap.parse(el) == {"b": ["1", "2"], "c": {"@x": "y", "#text": "t"}, "d": ""}


def test_fault_not_authorized():
    f = ET.fromstring(
        '<s:Fault xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:ter="http://www.onvif.org/ver10/error">'
        "<s:Code><s:Value>s:Sender</s:Value><s:Subcode><s:Value>ter:NotAuthorized</s:Value></s:Subcode></s:Code>"
        "<s:Reason><s:Text>Sender not Authorized</s:Text></s:Reason></s:Fault>")
    e = _fault(f, 400)
    assert e.not_authorized and e.code == "Sender" and e.subcodes == ["NotAuthorized"]


def test_security_header_uses_device_clock():
    d = OnvifDevice("10.0.0.1", "admin", "secret")
    d._time_offset = 3600.0
    xml = d._envelope("tds", "GetUsers", None, secure=True, action="x", to=None)
    assert b"PasswordDigest" in xml and b"secret" not in xml


def test_host_rewrite_keeps_port_and_path():
    d = OnvifDevice("192.168.0.50:8000")
    assert d._fix_host("http://10.9.9.9:8899/onvif/media") == "http://192.168.0.50:8899/onvif/media"
    assert d.authed_uri("rtsp://192.168.0.50:554/s") == "rtsp://192.168.0.50:554/s"
    d.set_credentials("a b", "p@ss/1")
    assert d.authed_uri("rtsp://192.168.0.50:554/s") == "rtsp://a%20b:p%40ss%2F1@192.168.0.50:554/s"


def test_discovery_parse_and_scopes():
    msg = (b'<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" '
           b'xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" '
           b'xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing"><e:Body><d:ProbeMatches><d:ProbeMatch>'
           b"<a:EndpointReference><a:Address>urn:uuid:1</a:Address></a:EndpointReference>"
           b"<d:Types>dn:NetworkVideoTransmitter</d:Types>"
           b"<d:Scopes>onvif://www.onvif.org/name/My%20Cam onvif://www.onvif.org/location/city/x "
           b"onvif://www.onvif.org/hardware/HW1</d:Scopes>"
           b"<d:XAddrs>http://169.254.1.1/onvif/device_service http://192.168.0.9:8000/onvif/device_service</d:XAddrs>"
           b"</d:ProbeMatch></d:ProbeMatches></e:Body></e:Envelope>")
    dev = _parse(msg, "192.168.0.9")
    assert dev.name == "My Cam" and dev.hardware == "HW1" and dev.location == "city/x"
    assert dev.xaddr == "http://192.168.0.9:8000/onvif/device_service"
    assert scope_value(["onvif://www.onvif.org/name/"], "name") == ""


def test_expand_targets():
    assert expand_targets(["10.1.2.100-102", "10.0.0.1"]) == ["10.1.2.100", "10.1.2.101", "10.1.2.102", "10.0.0.1"]
    assert len(expand_targets(["192.168.5.0/24"])) == 254


def test_parse_notification():
    n = {"Topic": {"@Dialect": "x", "#text": "tns1:RuleEngine/CellMotionDetector/Motion"},
         "Message": {"Message": {"@UtcTime": "T", "@PropertyOperation": "Changed",
                                 "Source": {"SimpleItem": [{"@Name": "Rule", "@Value": "R"}]},
                                 "Data": {"SimpleItem": {"@Name": "IsMotion", "@Value": "true"}}}}}
    ev = parse_notification(n)
    assert ev["topic"].endswith("/Motion") and ev["source"] == {"Rule": "R"} and ev["data"] == {"IsMotion": "true"}


def test_password_digest_onvif_spec_vector():
    # example from the ONVIF Core Specification, "Username token profile"
    import base64
    from odm_linux.onvif.client import password_digest
    d = password_digest(base64.b64decode("LKqI6G/AikKCQrN0zqZFlg=="), "2010-09-16T07:50:45Z", "userpassword")
    assert base64.b64encode(d) == b"tuOSpGlFlIXsozq4HFNeeGeFLEI="


def test_expand_targets_exclude():
    from odm_linux.onvif.discovery import expand_targets
    assert expand_targets(["10.0.0.1-5"], ["10.0.0.3", "10.0.0.5"]) == ["10.0.0.1", "10.0.0.2", "10.0.0.4"]


def test_sweep_off_by_default_and_old_key_dropped(tmp_path, monkeypatch):
    import json
    from odm_linux import config
    monkeypatch.setattr(config, "PATH", tmp_path / "c.json")
    (tmp_path / "c.json").write_text(json.dumps({"sweep_local": True}))
    cfg = config.load()
    assert "sweep_local" not in cfg and cfg["sweep_local_subnets"] is False
    assert config.sweep_targets(cfg) == []
    cfg["sweep_networks"] = ["192.168.0.0/30"]
    assert config.sweep_targets(cfg) == ["192.168.0.1", "192.168.0.2"]


def test_decoy_interfaces_are_skipped():
    from odm_linux.onvif.discovery import _usable_iface
    assert not _usable_iface({"ifname": "docker0", "flags": ["UP"]})
    assert _usable_iface({"ifname": "wlan0", "flags": ["UP", "BROADCAST"]})


def test_ptz_position_and_absolute_move_requests(monkeypatch):
    from odm_linux.onvif.client import OnvifDevice
    d = OnvifDevice("10.0.0.1")
    sent = []

    def fake(service, op, params=None, **kw):
        sent.append((op, params))
        if op == "GetStatus":
            return {"PTZStatus": {"Position": {"PanTilt": {"@x": "-0.1", "@y": "0.25"}, "Zoom": {"@x": "0"}},
                                  "MoveStatus": {"PanTilt": "IDLE", "Zoom": "IDLE"}, "UtcTime": "T"}}
        return ""

    monkeypatch.setattr(d, "call", fake)
    assert d.ptz_position("p") == {"pan": -0.1, "tilt": 0.25, "zoom": 0.0, "moving": False, "utc": "T"}
    d.ptz_absolute_move("p", 2.0, -0.5, 0.3)
    op, params = sent[-1]
    assert op == "AbsoluteMove"
    assert params["Position"] == {"PanTilt": {"@x": 1.0, "@y": -0.5}, "Zoom": {"@x": 0.3}}
    import pytest
    from odm_linux.onvif.client import OnvifError
    with pytest.raises(OnvifError):
        d.ptz_absolute_move("p", 0.1, None)
