# Security policy

## Supported versions

Only the latest release of servitor receives security fixes. A machine with
`REPO=Thanaen/servitor` in `/etc/servitor/update.conf` installs it during the
night, and `sudo servitor-update` starts the update right away. Without that
line, nothing is updated, by night or by hand.

## Report a vulnerability

Do not open a public issue. Report it privately on TanStack Source:
[open an issue](https://source.tanstack.com/@Thanaen/servitor/issues/new) and turn on **Private issue**.
Only you and the maintainer can read it.

Include what an attacker can do, the steps to reproduce it, and the version
(`sudo servitor-doctor` shows it). You can write in English or in French. Do not
include a working token.

servitor is maintained by one person in their free time, so an answer can take a
few days. Once a fix ships, the release notes credit you unless you ask
otherwise.

## Scope

In scope:

- the separation between the parts, as the table in the
  [README](README.md#ce-que-lagent-ne-peut-pas-faire) describes it: a container
  that reaches the machine, the local network or another channel's files, or a
  part that reads a secret it should not have;
- an action that should wait for an approval and runs without one, or an approval
  that shows something other than what runs;
- a memory or a message that leaves the conversation it belongs to;
- the installer, the updates and their signature;
- the site and the install guides at `https://servitor.thanaen.dev`.

Out of scope:

- what the owner of the machine can do: they can read everything the bot keeps;
- what a person or a service does with an access the owner granted;
- the known limit in the README: in the browser, a click can send data to the
  page already open.
