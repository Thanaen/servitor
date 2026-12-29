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
en() { grep -qE '^lang *= *en *$' $ETC/servitor.conf; }
tell() { # tell <text for SQL> : a private message to the owner. Fails when it could not be written, or when the owner never wrote to the bot.
  local owner; owner=$(sed -nE 's/^owner *= *([0-9]+).*/\1/p' $ETC/servitor.conf)
  [ "$(sqlite3 -cmd '.timeout 20000' "$DB" "INSERT INTO outbox(place_id, body, nonce, state, at) SELECT CAST(value AS INTEGER), '$1', 'maj-$(date +%s)', 'attente', strftime('%s','now') FROM meta WHERE key = 'dm:$owner'; SELECT changes()")" = 1 ]
}
save() ( # save <name> : a consistent copy, even while the gateway writes. A subshell, so its trap leaves the one of the caller alone.
  # Callers may use it in a condition, where « set -e » does nothing: each step says its own failure.
  [ -f "$DB" ] || exit 0
  install -d -m 700 "$SAVES" && exec 9> "$SAVES/.lock" || die "Impossible d'écrire dans $SAVES."
  flock -n 9 || { say "Une autre sauvegarde est en cours : j'attends sa fin."; flock -w 3600 9; } || die "Une autre sauvegarde est en cours depuis une heure."
  clean() { rm -f "$SAVES"/*.tmp "$SAVES"/*.tmp-*; } # With the lock, whatever is left comes from a copy that was cut.
  trap clean EXIT; clean
  # The open read holds one version of the base. Without it, the copy starts again at each write of the gateway and may never end.
  sqlite3 "$DB" ".timeout 20000" "BEGIN; SELECT count(*) FROM meta;" ".backup '$SAVES/$1.tmp'" >/dev/null || die "La copie de la base a échoué."
  [ "$(sqlite3 "$SAVES/$1.tmp" 'PRAGMA integrity_check')" = ok ] || die "La copie est abîmée."
  zstd -q -f "$SAVES/$1.tmp" -o "$SAVES/$1.zst.tmp" && chmod 600 "$SAVES/$1.zst.tmp" && mv "$SAVES/$1.zst.tmp" "$SAVES/$1.db.zst" || die "La compression de la copie a échoué."
)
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
