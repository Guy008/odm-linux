"""Minimal SOAP 1.2 plumbing for ONVIF: build requests from Python values,
parse responses into plain dicts. No WSDL needed.

Request values
--------------
dict    -> child elements.  Keys:
             "Name"      element; namespace = service ns at the top level of
                         the request, ONVIF schema (tt) below it
             "pfx:Name"  element in an explicit namespace prefix (see NS)
             "@attr"     XML attribute
             "#text"     text content
list    -> the element is repeated once per item
bool    -> "true"/"false";  None -> element omitted

Response values
---------------
Elements become dicts keyed by local name (attributes as "@name", text of a
mixed element as "#text"); leaf elements become str; repeated elements become
lists. Use aslist() whenever a field may repeat.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

NS = {
    "s": "http://www.w3.org/2003/05/soap-envelope",
    "wsa": "http://www.w3.org/2005/08/addressing",
    "wsse": "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd",
    "wsu": "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd",
    "wsnt": "http://docs.oasis-open.org/wsn/b-2",
    "wstop": "http://docs.oasis-open.org/wsn/t-1",
    "tt": "http://www.onvif.org/ver10/schema",
    "tds": "http://www.onvif.org/ver10/device/wsdl",
    "trt": "http://www.onvif.org/ver10/media/wsdl",
    "tr2": "http://www.onvif.org/ver20/media/wsdl",
    "timg": "http://www.onvif.org/ver20/imaging/wsdl",
    "tptz": "http://www.onvif.org/ver20/ptz/wsdl",
    "tev": "http://www.onvif.org/ver10/events/wsdl",
    "tan": "http://www.onvif.org/ver20/analytics/wsdl",
    "tmd": "http://www.onvif.org/ver10/deviceIO/wsdl",
    "trc": "http://www.onvif.org/ver10/recording/wsdl",
    "tse": "http://www.onvif.org/ver10/search/wsdl",
    "trp": "http://www.onvif.org/ver10/replay/wsdl",
    "trv": "http://www.onvif.org/ver10/receiver/wsdl",
    "tns1": "http://www.onvif.org/ver10/topics",
}
for _p, _u in NS.items():
    ET.register_namespace(_p, _u)


def q(prefix: str, name: str) -> str:
    return "{%s}%s" % (NS[prefix], name)


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else str(tag)


def aslist(v) -> list:
    if v is None or v == "":
        return []
    return v if isinstance(v, list) else [v]


def text_of(v, default: str = "") -> str:
    """Text of a parsed value that may be a str or a dict with #text."""
    if v is None:
        return default
    if isinstance(v, dict):
        return str(v.get("#text", default))
    return str(v)


def as_bool(v) -> bool:
    return text_of(v).strip().lower() in ("true", "1")


def _scalar(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")


def check_name(name: str) -> str:
    """Element / attribute names come from callers (and, through odm-server,
    from remote clients): refuse anything that is not a plain XML name, so a
    key can never inject markup into the signed envelope."""
    if not isinstance(name, str) or not _NAME.match(name):
        raise ValueError("invalid XML name: %r" % (name,))
    return name


def build(parent: ET.Element, key: str, value, ns_prefix: str, depth: int = 0) -> None:
    """Append element(s) `key` with `value` under `parent`."""
    if depth > 32:
        raise ValueError("parameters nested too deeply")
    if value is None:
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            build(parent, key, item, ns_prefix, depth)
        return
    if ":" in key:
        pfx, name = key.split(":", 1)
    else:
        pfx, name = (ns_prefix if depth == 0 else "tt"), key
    if pfx not in NS:
        raise ValueError("unknown namespace prefix: %r" % (pfx,))
    el = ET.SubElement(parent, q(pfx, check_name(name)))
    if isinstance(value, dict):
        for k, v in value.items():
            if v is None:
                continue
            if k.startswith("@"):
                el.set(check_name(k[1:]), _scalar(v))
            elif k == "#text":
                el.text = _scalar(v)
            else:
                build(el, k, v, ns_prefix, depth + 1)
    else:
        el.text = _scalar(value)


def parse(el: ET.Element):
    """Element -> dict / str (see module docstring)."""
    children = list(el)
    attrs = {"@" + local(k): v for k, v in el.attrib.items()}
    if not children:
        txt = (el.text or "").strip()
        if attrs:
            if txt:
                attrs["#text"] = txt
            return attrs
        return txt
    out: dict = dict(attrs)
    for ch in children:
        name = local(ch.tag)
        val = parse(ch)
        if name in out:
            if not isinstance(out[name], list):
                out[name] = [out[name]]
            out[name].append(val)
        else:
            out[name] = val
    txt = (el.text or "").strip()
    if txt:
        out["#text"] = txt
    return out


def pretty(xml_bytes: bytes | str) -> str:
    try:
        root = ET.fromstring(xml_bytes)
        ET.indent(root)
        return ET.tostring(root, encoding="unicode")
    except ET.ParseError:
        return xml_bytes.decode("utf-8", "replace") if isinstance(xml_bytes, bytes) else xml_bytes


def get(d, *path, default=None):
    """Safe nested lookup: get(resp, 'Capabilities', 'Media', 'XAddr')."""
    cur = d
    for p in path:
        if isinstance(cur, list):
            cur = cur[0] if cur else None
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur
