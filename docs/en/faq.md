# FAQ

[Manual index](index.md) · [עברית](../he/faq.md)

**Is this the Windows "ONVIF Device Manager"?**
No. It is a new, independent Python implementation with a similar set of
screens. No code from the Windows program is included. Not affiliated with
ONVIF or with the authors of the Windows ODM.

**Does it record video?**
No. It is a management and viewing tool, not an NVR.

**Does it work with my camera?**
If the camera supports ONVIF and ONVIF is enabled, most likely yes for the
basics. See [Compatibility](compatibility.md).

**Why are my cameras not found by Refresh?**
Most often multicast is blocked. Add your camera network under **Settings**, or
add the camera by address. See [Troubleshooting](troubleshooting.md).

**Are my passwords safe?**
They are stored in plain text in a file only your user can read (mode 600) and
are never printed. See [Security](security.md).

**Can I use it over the internet?**
Not directly. Use a VPN or SSH tunnel to your network, optionally with
[odm-server](server.md), which itself is plain HTTP.

**Will changing settings break my recorder?**
It can: changing network settings, users or the video encoder can disconnect
recorders using the camera. The app warns before these changes.

**Can I script it?**
Yes, with `odm` (JSON output for most commands) or the [Python library](library.md).

**Does it run on Windows?**
There is an experimental Windows installer, tested only by CI. Linux is the
main platform.

**Can it change a setting that has no screen?**
Yes: the ONVIF explorer in the app, or `odm call`, can send any ONVIF operation.
