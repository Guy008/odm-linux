"""Stored accounts and manually added devices (~/.config/odm-linux/config.json, mode 0600)."""
from __future__ import annotations

import json
import os
from pathlib import Path

def _config_dir() -> Path:
    if os.environ.get("ODM_CONFIG_DIR"):
        return Path(os.environ["ODM_CONFIG_DIR"])
    if os.name == "nt":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "odm-linux"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "odm-linux"


PATH = _config_dir() / "config.json"

_DEFAULT = {"default_account": {"username": "", "password": ""},
            "accounts": {},          # host -> {"username", "password"}
            "manual_devices": [],
            "server": {"url": "", "token": ""},  # odm-server to use instead of direct access
            "sweep_networks": [],    # CIDRs / ranges probed by unicast (the cameras' network)
            "sweep_exclude": [],     # addresses never probed (decoys, sensitive hosts)
            # Probe every address of every local subnet. Off by default: on a
            # network with an intrusion-detection decoy this could raise alarms.
            "sweep_local_subnets": False}


def load() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    try:
        cfg.update(json.loads(PATH.read_text()))
    except (OSError, ValueError):
        pass
    cfg.pop("sweep_local", None)  # 0.1.0 key that defaulted to sweeping everything
    return cfg


def sweep_targets(cfg: dict) -> list[str]:
    """Addresses to probe by unicast, from the configuration only."""
    from .onvif.discovery import expand_targets, local_networks
    nets = list(cfg.get("sweep_networks", []))
    if cfg.get("sweep_local_subnets"):
        nets += local_networks()
    return expand_targets(nets, cfg.get("sweep_exclude", []))


def save(cfg: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = PATH.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, PATH)


def account_for_xaddr(cfg: dict, xaddr: str) -> tuple[str, str]:
    """Account stored for host:port, else for host, else the default."""
    from urllib.parse import urlsplit
    u = urlsplit(xaddr)
    acc = cfg.get("accounts", {})
    for key in (u.netloc, u.hostname or ""):
        if key in acc:
            return acc[key].get("username", ""), acc[key].get("password", "")
    return account_for(cfg, u.hostname or "")


def account_for(cfg: dict, host: str) -> tuple[str, str]:
    acc = cfg.get("accounts", {}).get(host) or cfg.get("default_account") or {}
    return acc.get("username", ""), acc.get("password", "")
