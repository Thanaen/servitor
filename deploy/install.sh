#!/bin/bash
# Installe servitor sur une machine Ubuntu 24.04 ou Debian 13 qui lui est réservée. Peut être relancé sans risque.
set -euo pipefail
here=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); . "$here/deploy/lib.sh"
[ -x "$here/servitor" ] || die "Lance-moi depuis une archive de servitor."
# Without this systemd cannot hand secrets to services. A normal machine has it; some containers do not.
[ "$(findmnt -no PROPAGATION /)" = shared ] || die "La racine n'est pas « shared » : lance « mount --make-rshared / » à chaque démarrage, puis recommence."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates curl jq zstd openssl socat sqlite3 minisign haproxy squid-openssl podman uidmap slirp4netns passt fuse-overlayfs catatonit dbus-user-session unattended-upgrades >/dev/null
# Their own services are not used: ours have their own files.
systemctl disable -q --now haproxy squid 2>/dev/null || true
getent group servitor-tools >/dev/null || groupadd -r servitor-tools
for u in servitor servitor-brain; do id $u >/dev/null 2>&1 || useradd -r -M -d /nonexistent -s /usr/sbin/nologin $u; done
id servitor-hands >/dev/null 2>&1 || useradd -r -m -d /var/lib/servitor-hands -s /usr/sbin/nologin servitor-hands
grep -q ^servitor-hands: /etc/subuid || usermod --add-subuids 700000-765535 --add-subgids 700000-765535 servitor-hands
chmod 700 /var/lib/servitor-hands; loginctl enable-linger servitor-hands
u=$(id -u servitor-hands); for i in $(seq 30); do [ -S /run/user/$u/bus ] && break; sleep 1; done

v=$("$here/servitor" version 2>&1); d=$OPT/versions/$v
if [ "$here" != "$d" ]; then install -d "$d"; cp -rT "$here/deploy" "$d/deploy"; install -m 755 "$here/servitor" "$d/servitor.new"; mv "$d/servitor.new" "$d/servitor"; chown -R root:root "$d"; fi
get_claude "${CLAUDE_VERSION:-$CLAUDE_VERSION_DEFAULT}"
point $OPT/current "$d"; point $OPT/claude/current "$OPT/claude/${CLAUDE_VERSION:-$CLAUDE_VERSION_DEFAULT}"

install -d -m 755 $ETC; install -d -m 700 $ETC/secrets $SAVES; [ -f $ETC/claude_token ] || install -m 600 /dev/null $ETC/claude_token
[ -f $ETC/servitor.conf ] || install -m 644 "$d/deploy/servitor.conf" $ETC/servitor.conf
[ -f $ETC/update.pub ] || [ ! -f "$d/deploy/update.pub" ] || install -m 644 "$d/deploy/update.pub" $ETC/update.pub
printf 'HOME=/var/lib/servitor-hands\nXDG_RUNTIME_DIR=/run/user/%s\nDBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/%s/bus\nPATH=/usr/bin:/bin:/usr/sbin:/sbin\n' $u $u > $ETC/hands.env
install -d -m 755 -o servitor -g servitor-tools /var/lib/servitor; chmod 700 /var/lib/servitor

e=/var/lib/servitor-egress; install -d -m 755 -o proxy -g proxy $e; touch $e/domains.txt
if [ ! -f $e/ca.pem ]; then
  (umask 077; openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=Servitor, conteneurs de cette machine" -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign,cRLSign -keyout $e/key -out $e/crt 2>/dev/null; cat $e/key $e/crt > $e/ca.pem; mv $e/crt $e/ca.crt; rm $e/key)
  chown proxy:proxy $e/ca.pem; chmod 400 $e/ca.pem; chmod 644 $e/ca.crt
fi
[ -d $e/ssl_db ] || { /usr/lib/squid/security_file_certgen -c -s $e/ssl_db -M 4MB >/dev/null; chown -R proxy:proxy $e/ssl_db; }
printf 'd /run/servitor-egress 0755 root root -\nd /run/servitor-egress/paquets 0755 root root -\nd /run/servitor-egress/web 0755 root root -\n' > /etc/tmpfiles.d/servitor.conf
systemd-tmpfiles --create /etc/tmpfiles.d/servitor.conf

# Units are links into the current version, so an update or a return changes them too.
for f in $OPT/current/deploy/units/*; do ln -sfn "$f" /etc/systemd/system/$(basename "$f"); done
for s in secret doctor backup restore update import; do ln -sfn $OPT/current/deploy/servitor-$s /usr/local/sbin/servitor-$s; done
systemctl daemon-reload; systemctl reset-failed "servitor-*" 2>/dev/null || true
systemctl enable -q --now servitor-front servitor-egress servitor-egress-paquets.socket servitor-egress-web.socket servitor-brain.socket servitor-hands.socket servitor-domains.path servitor-backup.timer servitor-update.timer servitor-images.timer
systemctl restart servitor-front servitor-egress
hands podman image exists localhost/servitor-nav:latest || { say "Construction des images, quelques minutes…"; $OPT/current/deploy/servitor-images; }
systemctl enable -q servitor-gateway
if [ -s $ETC/secrets/discord_token ] && grep -qE '^owner *= *[0-9]+' $ETC/servitor.conf; then systemctl restart servitor-gateway; say "Installé. Vérifie avec : sudo servitor-doctor"
else say "Installé. Il reste à remplir $ETC/servitor.conf, puis : sudo servitor-secret discord_token ; sudo servitor-secret claude_token ; sudo systemctl start servitor-gateway"; fi
