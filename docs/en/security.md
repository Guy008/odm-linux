# Security

[Manual index](index.md) · [עברית](../he/security.md)

To report a vulnerability, see [SECURITY.md](../../SECURITY.md) (private
report, please - not a public issue).

## Where your passwords are stored

- Camera logins are stored in `~/.config/odm-linux/config.json`
  (Windows: `%APPDATA%\odm-linux\config.json`).
- They are stored **in plain text**, protected by file permissions: the file is
  created with mode **600** (only your user can read it) and its folder with
  mode 700. Anyone with root access, or access to your user account or
  your backups, can read them. Use a dedicated ONVIF user with the lowest role
  that does the job.
- The odm-server token is in `server.json`, also mode 600.
- `./uninstall.sh --purge` deletes the settings; package removal keeps them.

## What is never shown

- Passwords are never printed or logged. `odm account list` shows user names only.
- Stream URIs are shown **without** credentials - in the app and in
  `odm stream-uri` - unless you pass `--with-credentials`.
- The token field in the app is masked.
- Bug reports: still remove passwords, tokens, public IPs and serial numbers.

## Network behaviour

- ONVIF on most cameras is **plain HTTP**. The login is sent as a digest, not
  in clear text, but the traffic itself (settings, stream addresses) can be seen
  by anyone on the camera network. Keep cameras on a trusted network.
- **Snapshots**: many cameras only support HTTP Basic for the snapshot URL.
  ODM Linux then sends the password Basic-encoded to the camera itself
  (redirects are never followed, so it cannot be sent elsewhere). On an
  untrusted network this can be observed. Library users can set
  `allow_basic_auth = False`.
- **TLS verification is off by default** for cameras reached over `https://`,
  because cameras nearly always use self-signed certificates. Library users
  can pass `verify_tls=True`.
- Proxy environment variables are ignored for camera traffic.
- Discovery only probes networks you configure; probing all local subnets is
  off by default.

## odm-server

- **Read-only by default**; writes need `allow_writes: true` and are logged.
- **Blocked reads** (backup, support dump, system log, users, certificates,
  access policy, 802.1X, ...) are refused even with writes enabled.
- Only the cameras in `server.json`; only listed clients; token required;
  one explicit bind address.
- **Plain HTTP, no TLS.** Do not expose it to the internet. Across untrusted
  networks use a VPN (WireGuard) or an SSH tunnel, for example:

  ```bash
  ssh -N -L 8790:10.1.2.10:8790 user@10.1.2.10
  ```

  Then use Server `127.0.0.1:8790` in the app. The tunnelled connections reach
  the server from its own address (`10.1.2.10`), so add that address to
  `clients`.

- Never publish the token. `odm-server init --force` creates a new one
  (and rewrites the file - re-add your settings).

## Changes that can lock you out

The app asks before network, user, encoder, profile deletion, restore,
firmware, reboot and factory-reset changes. Write down current values before
changing a camera you cannot reach physically.
