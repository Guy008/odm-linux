# Security policy

ODM Linux handles camera passwords and can change camera settings, so security
reports are taken seriously.

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private reporting:
the repository's **Security** tab > **Report a vulnerability**.
You should get an answer within a week.

## What ODM Linux does to protect you

- Settings file `~/.config/odm-linux/config.json` and `server.json` are created with mode 600.
- Passwords are never printed or logged; stream URIs are shown without
  credentials unless `--with-credentials` is given.
- `odm-server` listens on one explicit address only, accepts listed clients with
  a token, reaches only configured cameras, and is read-only unless enabled.
  Even read-only, it refuses operations that reveal accounts, certificates,
  logs or backups.
- Request parameters are checked so no caller can smuggle extra SOAP
  operations into a request.
- Snapshot downloads never follow redirects to other hosts.
- Release artifacts come with `SHA256SUMS`; GitHub Actions are pinned to commits.

## Supported versions

Only the latest release gets security fixes.

## Things to know

- ONVIF itself is plain HTTP on most cameras; logins use a digest, but anyone
  on the camera network can see the traffic. Keep cameras on a trusted network.
- `odm-server` uses plain HTTP: the token can be sniffed on the network
  between the two computers. Use it only on a trusted LAN, or through a VPN
  (WireGuard) or an SSH tunnel.
- Passwords in `config.json` are stored in plain text, protected only by file
  permissions (readable by your user and by root). Use a camera account with
  the lowest rights that is enough for what you do.
- HTTPS certificates of cameras are not verified (cameras use self-signed ones).
