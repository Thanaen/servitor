# Install servitor

A guide for an agent (Claude Code, Codex…) installing [servitor](https://servitor.thanaen.dev/en), a Discord bot for a small group, on someone's own server. A person can also follow it by hand.

The bot speaks English: step 4 sets it. The installer and the checks still print French in the terminal: translate for the person when needed.

## Rules for the agent

- **Never ask for a token in the conversation, and never read one.** The person types both secrets in their own terminal, in step 5.
- Show the `sudo` commands and wait for approval before the first one. The installation adds packages, users and services.
- If a check fails, stop and say why. Bypass neither the signature nor the checksum.
- Ask the person whether the machine already serves another purpose. The installation stops and disables the system's `haproxy` and `squid` services.

## 1. Check the machine

You need:

- Ubuntu 24.04, Ubuntu 25.10 or Debian 13, preferably a machine used only by the bot;
- an x86_64 processor;
- at least 2 GB of memory, 4 GB if several people use it at the same time;
- `sudo` access;
- a Claude subscription, for the bot's brain.

```sh
. /etc/os-release; echo "$PRETTY_NAME"; uname -m; free -h; findmnt -no PROPAGATION /
```

The last line must be `shared`. Otherwise the installation will stop and say what to do.

## 2. Download and verify

On the server, in an empty folder:

```sh
sudo apt-get update && sudo apt-get install -y curl minisign zstd
(
set -e
url=https://source.tanstack.com/@Thanaen/servitor/releases/latest/download
curl -fLO "$url/derniere" -fLO "$url/derniere.minisig"
minisign -Vm derniere -P RWRxvT5UaZFd+nck3+03qhom2H98+z8LTxIVo5x8C9uOVVZur8pc2YJt
read -r version checksum _ < derniere
curl -fLO "$url/servitor-$version-x86_64.tar.zst"
echo "$checksum  servitor-$version-x86_64.tar.zst" | LC_ALL=C sha256sum -c
)
```

You must see `Signature and comment signature verified`, then `OK`. The block stops at the first error: in that case, install nothing.

## 3. Install

```sh
read -r version _ < derniere
mkdir -p servitor && tar --zstd -xf "servitor-$version-x86_64.tar.zst" -C servitor && sudo servitor/deploy/install.sh < /dev/null
```

In the same folder. Allow a few minutes for the container images to build. The command is safe to run again. Keep `< /dev/null`: the only question of the installation is for the person, in step 8.

## 4. Create the bot on Discord

The person does this in their browser, on the [Discord portal](https://discord.com/developers/applications):

1. Create an application.
2. In "Installation", set "Install Link" to "None". Discord requires it before the bot can be made private.
3. In "Bot", turn on "Message Content Intent" and turn off "Public Bot".
4. Open this link, with the application ID in place of `ID`, and choose the server:

   ```text
   https://discord.com/oauth2/authorize?client_id=ID&scope=bot+applications.commands&permissions=309237763136
   ```

Then ask the person for their Discord user ID: developer mode, right-click on their name, "Copy User ID". It is not a secret. Write it in `/etc/servitor/servitor.conf`, on the `owner =` line. In the same file, set `tz =` to their time zone, for example `Europe/London`, and `lang = en`.

## 5. Store the two secrets

**The person runs these commands themselves, in their own terminal.** Nothing is displayed when they paste.

```sh
claude setup-token                  # on a machine that has a browser
sudo servitor-secret claude_token
sudo servitor-secret discord_token
```

The Discord token is in "Bot", under the "Reset Token" button.

## 6. Start and check

```sh
sudo systemctl start servitor-gateway
sudo servitor-doctor
```

No line may start with ❌. Lines starting with "Version", `-` or `➖` are only information. Right after an installation, "pas de sauvegarde depuis deux jours" (no backup for two days) is normal: `sudo servitor-backup` makes one right away. Finally, the person mentions the bot on Discord, and it replies.

## 7. Automatic updates, if the person wants them

```sh
echo 'REPO=Thanaen/servitor' | sudo tee /etc/servitor/update.conf
```

Every night, the machine checks the signature, makes a backup, updates, tests, and goes back if the new version does not work.

## 8. Technical report, if the person wants it

Show them the full text below, ask them to choose, and wait for their answer. Do not answer for them, and do not take a request such as "install everything" as consent.

> **Help improve servitor?**
>
> Once a week, this machine can send a technical report to the project: the version of the bot, the size of its database in three classes and rounded performance figures (response times, cache share, failure rate, request size, memory, processor, disconnections). It contains no message, no name and no identifier.
>
> Vercel, which receives it, sees your IP address while it is sent. The address is not in the report and is not passed on to PostHog, which keeps the report.
>
> It is optional and you can change your mind. Details, including how long it is kept: https://servitor.thanaen.dev/en/telemetry
>
> Send this report?

If they clearly say yes:

```sh
sudo servitor-telemetry on
```

Otherwise, do nothing: nothing is sent.
