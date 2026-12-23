# Releasing (maintainers)

1. Update `__version__` in `src/odm_linux/__init__.py`, `pkgver` in
   `packaging/arch/PKGBUILD`, and move the CHANGELOG entry from "unreleased"
   to the date.
2. `python -m pytest -q`, then locally (needs docker or podman):
   `packaging/build-packages.sh && packaging/build-appimage.sh`
3. Commit, then tag and push: `git tag -a v0.2.0 -m v0.2.0 && git push --follow-tags`
4. The **Release** workflow builds the `.deb`, `.rpm`, Arch package, AppImage,
   wheel/sdist and the Windows installer and zip, and creates a **draft**
   release with `SHA256SUMS`. Check the files, then publish the draft by pushing
   `.github/release-notes/vX.Y.Z.md` (the **Publish release** workflow verifies
   the files first), or with the button on GitHub.
5. AUR: in the AUR repo, copy `packaging/arch/PKGBUILD`, run `updpkgsums`
   and `makepkg --printsrcinfo > .SRCINFO`, commit and push.
