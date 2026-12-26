# shellcheck shell=bash
# Shared by the scripts of servitor. Sourced, never run.
set -euo pipefail
ETC=/etc/servitor; OPT=/opt/servitor; DB=/var/lib/servitor/servitor.db; SAVES=/var/backups/servitor
CLAUDE_VERSION_DEFAULT=2.1.358
say() { printf '%s\n' "$*" >&2; }
die() { say "$*"; exit 1; }
[ "$(id -u)" = 0 ] || die "À lancer avec sudo."
hands() { # Runs something as the user of the containers.
  local u; u=$(id -u servitor-hands)
  (cd /var/lib/servitor-hands && setpriv --reuid servitor-hands --regid servitor-hands --init-groups env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME=/var/lib/servitor-hands XDG_RUNTIME_DIR=/run/user/$u DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$u/bus "$@")
}
doctor() { # doctor [court] : the doctor sees exactly what the gateway sees.
  systemd-run --quiet --wait --pipe --collect -p User=servitor -p Group=servitor-tools -p UMask=0077 \
    -p LoadCredential=secrets:$ETC/secrets -p ProtectSystem=strict -p ReadWritePaths=/var/lib/servitor -p NoNewPrivileges=yes \
    "$OPT/current/servitor" doctor "$@"
}
save() { # save <name> : a consistent copy, even while the gateway writes.
  [ -f "$DB" ] || return 0
  install -d -m 700 "$SAVES"
  sqlite3 "$DB" ".timeout 20000" ".backup '$SAVES/$1.tmp'"
  [ "$(sqlite3 "$SAVES/$1.tmp" 'PRAGMA integrity_check')" = ok ] || die "La copie est abîmée : $SAVES/$1.tmp"
  zstd -q -f --rm "$SAVES/$1.tmp" -o "$SAVES/$1.db.zst"; chmod 600 "$SAVES/$1.db.zst"
}
idle() { # Waits up to 30 minutes for a moment without work.
  local n=0
  while [ "$(sqlite3 -cmd '.timeout 20000' "$DB" "SELECT count(*) FROM turn WHERE state = 'actif'")" != 0 ]; do n=$((n+1)); [ $n -lt 180 ] || return 1; sleep 10; done
}
alive() { # The gateway is well when Discord and the scheduler both signed after its start.
  local since=$1 n=0
  while [ $n -lt 60 ]; do
    [ "$(sqlite3 -cmd '.timeout 20000' "$DB" "SELECT count(*) FROM meta WHERE key IN ('discord_ok','agenda_ok') AND CAST(value AS INTEGER) >= $since")" = 2 ] && return 0
    n=$((n+1)); sleep 2
  done
  return 1
}
get_claude() { # get_claude <version> : official binary, checked against the official manifest.
  local v=$1 base=https://downloads.claude.ai/claude-code-releases/$1 d=$OPT/claude/$1 sum
  [ -x "$d/claude" ] && return 0
  case "$(uname -m)" in x86_64) local p=linux-x64 ;; aarch64) local p=linux-arm64 ;; *) die "Processeur inconnu" ;; esac
  sum=$(curl -fsSL "$base/manifest.json" | jq -re --arg p $p '.platforms[$p].checksum')
  install -d "$d"; curl -fsSL -o "$d/claude.tmp" "$base/$p/claude"
  echo "$sum  $d/claude.tmp" | sha256sum -c --quiet || { rm -f "$d/claude.tmp"; die "Empreinte de claude $v incorrecte"; }
  chmod 755 "$d/claude.tmp"; mv "$d/claude.tmp" "$d/claude"
}
link_units() { # Units are links into the current version, so an update or a return changes them too.
  local f; for f in $OPT/current/deploy/units/*; do ln -sfn "$f" "/etc/systemd/system/$(basename "$f")" || return 1; done
  find /etc/systemd/system -maxdepth 1 -name 'servitor-*' -xtype l -delete
  systemctl daemon-reload
}
point() { ln -sfn "$2" "$1.new"; mv -T "$1.new" "$1"; } # point <link> <target>, atomically
