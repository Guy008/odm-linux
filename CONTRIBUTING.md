# Contributing

Thanks for helping! Bug reports, camera compatibility reports, docs fixes and
code are all welcome.

## Development setup

```bash
git clone https://github.com/Guy008/odm-linux.git
cd odm-linux
python3 -m venv .venv
.venv/bin/pip install -e ".[gui,test]"
.venv/bin/python -m pytest -q
.venv/bin/odm-gui
```

## Guidelines

- Keep the dependency list short: the core needs only `requests`; the GUI
  only PySide6.
- No WSDL files or code generators: requests are plain dicts (see
  [docs/LIBRARY.md](docs/LIBRARY.md#request-dictionaries)).
- Anything that changes a camera must ask for confirmation in the GUI and must
  never print passwords. Stream URIs are shown without credentials unless the
  user explicitly asks.
- Add a test for parsing/logic changes (`tests/`). Tests must not need a real camera.
- One topic per pull request; describe what you tested and on which camera.

## Camera reports

A short issue saying "model X, firmware Y: works / section Z fails" is very
useful. Use the *Camera compatibility* template, and remove serial numbers,
MAC addresses and anything private from the output you paste.

## Releasing (maintainers)

1. Update `__version__` in `src/odm_linux/__init__.py` and `CHANGELOG.md`.
2. Tag: `git tag v0.2.0 && git push --tags`. The release workflow builds the
   wheel and source archive and attaches them to a GitHub release.
