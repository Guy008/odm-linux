import os

import pytest

from odm_linux import __version__, cli


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert __version__ in capsys.readouterr().out


@pytest.mark.skipif(os.name == "nt", reason="menu entries are Linux-only")
def test_desktop_entry_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert cli.main(["desktop"]) == 0
    app = tmp_path / "applications" / "odm-linux.desktop"
    icon = tmp_path / "icons/hicolor/scalable/apps/odm-linux.svg"
    assert app.exists() and icon.exists()
    assert "Exec=" in app.read_text() and "odm-gui" in app.read_text()
    assert cli.main(["desktop", "--remove"]) == 0
    assert not app.exists() and not icon.exists()


def test_account_set_needs_username():
    with pytest.raises(SystemExit):
        cli.main(["account", "set"])


def test_config_dir_override(monkeypatch, tmp_path):
    from odm_linux import config
    monkeypatch.setenv("ODM_CONFIG_DIR", str(tmp_path))
    assert config._config_dir() == tmp_path


def test_interfaces_without_ip_command(monkeypatch):
    """Windows/macOS have no `ip`: discovery must still list local IPv4 networks."""
    import shutil
    from odm_linux.onvif import discovery
    monkeypatch.setattr(shutil, "which", lambda name: None)
    for itf in discovery._ip_addr():
        assert itf["flags"] == ["UP"]
        assert itf["addr_info"][0]["prefixlen"] == 24
