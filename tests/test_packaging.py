import pytest

from odm_linux import __version__, cli


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert __version__ in capsys.readouterr().out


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
