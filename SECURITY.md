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

## Things to know

- ONVIF itself is plain HTTP on most cameras; logins use a digest, but anyone
  on the camera network can see the traffic. Keep cameras on a trusted network.
- `odm-server` uses plain HTTP; use a TLS proxy or VPN on untrusted networks.
