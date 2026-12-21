"""Regression tests for the security review (markup injection, limits)."""
import xml.etree.ElementTree as ET

import pytest

from odm_linux.onvif.client import OnvifDevice
from odm_linux.onvif.soap import NS


def _body(xml: bytes):
    return ET.fromstring(xml).find("{%s}Body" % NS["s"])


@pytest.mark.parametrize("params", [
    {"tds:x/></tds:GetDeviceInformation><tds:SystemReboot/><tds:GetDeviceInformation><tds:y": {}},
    {"@a=\"1\" b": "x"},
    {"Token": {"@a b": "1"}},
    {"bogus:Name": "x"},
    {"Na me": "x"},
])
def test_parameter_names_cannot_inject_markup(params):
    d = OnvifDevice("10.0.0.1", "admin", "secret")
    with pytest.raises(ValueError):
        d._envelope("tds", "GetDeviceInformation", params, secure=False, action="x", to=None)


def test_operation_name_is_checked():
    d = OnvifDevice("10.0.0.1")
    with pytest.raises(ValueError):
        d._envelope("tds", "GetX/><tds:SystemReboot", None, secure=False, action="x", to=None)


def test_values_are_escaped_and_body_has_one_operation():
    d = OnvifDevice("10.0.0.1")
    xml = d._envelope("tds", "GetDeviceInformation",
                      {"Token": "</tds:Token><tds:SystemReboot/>", "@attr": '"><x'},
                      secure=False, action="x", to=None)
    body = _body(xml)
    assert len(body) == 1
    assert body[0].find("{%s}Token" % NS["tds"]).text == "</tds:Token><tds:SystemReboot/>"


def test_deep_nesting_refused():
    v = "x"
    for _ in range(40):
        v = {"A": v}
    d = OnvifDevice("10.0.0.1")
    with pytest.raises(ValueError):
        d._envelope("tds", "GetX", {"A": v}, secure=False, action="x", to=None)
