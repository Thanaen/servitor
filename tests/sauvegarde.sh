#!/bin/bash
# À lancer en root, sur n'importe quelle machine Linux avec sqlite3, zstd et python3 : la vraie sauvegarde, dans un dossier à part,
# pendant que la base change sans arrêt, sur un disque plein, coupée en route. Ne touche pas à une installation.
# Le disque est un tmpfs de 64 Mo. Là où « mount » est interdit : DISQUE=<dossier d'un petit disque>, /dev/shm dans un conteneur.
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); w=$(mktemp -d); bad=0; writer=; mounted=
trap '[ -z "$writer" ] || kill $writer; [ -z "$mounted" ] || umount $w/disque; rm -rf "${disk:-$w}" $w' EXIT
mkdir -p $w/current $w/disque
if [ -n "${DISQUE:-}" ]; then disk=$(mktemp -d "$DISQUE/servitor.XXXX") || exit 1; else mount -t tmpfs -o size=64m tmpfs $w/disque || exit 1; mounted=1; disk=$w/disque/d; mkdir $disk; fi
free() { df --output=avail -B1 $disk | tail -1; }
[ "$(free)" -lt 100000000 ] || { echo "Ce disque est trop grand pour être rempli."; exit 1; } # This test fills it.
cp -r $here/deploy $w/current/deploy; db=$disk/db; saves=$disk/saves; day=$saves/jour-$(date +%F).db.zst
sed -i "s#^ETC=.*#ETC=$w; OPT=$w; DB=$db; SAVES=$saves#" $w/current/deploy/lib.sh; sed -i "s#^\. /opt/servitor#. $w#" $w/current/deploy/servitor-backup
echo "owner = 42" > $w/servitor.conf
q() { sqlite3 -cmd '.timeout 20000' $db "$1"; }
check() { if [ "$2" = "$3" ]; then echo "ok    $1"; else echo "ECHEC $1 : « $2 » au lieu de « $3 »"; bad=1; fi; }
backup() { timeout "${LIMIT:-60}" $w/current/deploy/servitor-backup 2>> $w/dit; echo $?; }
told() { q "SELECT count(*) FROM outbox WHERE place_id = 7 AND state = 'attente'"; }
rest() { find $saves -name '*.tmp*' | wc -l; }
q "PRAGMA journal_mode=wal; CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL); CREATE TABLE message(id INTEGER PRIMARY KEY, body TEXT);
CREATE TABLE outbox(id INTEGER PRIMARY KEY, place_id INTEGER NOT NULL, body TEXT NOT NULL, nonce TEXT NOT NULL UNIQUE, state TEXT NOT NULL, at INTEGER NOT NULL) STRICT;
INSERT INTO meta VALUES('dm:42','7'); WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i < 14000) INSERT INTO message(body) SELECT hex(randomblob(400)) FROM n" >/dev/null

# The writer commits far more often than a copy takes: only a copy of one fixed version can end.
python3 - $db <<'PY' &
import sqlite3, sys, time
c = sqlite3.connect(sys.argv[1], timeout=20, isolation_level=None)
while True: c.execute("INSERT INTO message(body) VALUES('pendant')"); time.sleep(.0005)
PY
writer=$!; sleep 1
before=$(q "SELECT max(id) FROM message"); code=$(backup); after=$(q "SELECT max(id) FROM message"); kill $writer; wait $writer 2>/dev/null; writer=
check "la copie finit pendant que la base change" "$code" 0
[ "$after" -gt "$before" ]; check "la base a bien changé pendant ce temps" $? 0
zstd -qd "$day" -o $w/copie; check "la copie est saine" "$(sqlite3 $w/copie 'PRAGMA integrity_check')" ok
check "elle a tout ce qui était écrit avant son début, sans trou" "$(sqlite3 $w/copie "SELECT max(id) >= $before AND count(*) = max(id) FROM message")" 1
check "rien ne traîne" "$(rest)" 0; check "une réussite ne dérange personne" "$(told)" 0

good=$(sha256sum < "$day"); touch $saves/jour-2020-01-01.tmp $saves/jour-2020-01-01.tmp-journal
head -c $(( $(free) - 8000000 )) /dev/zero > $disk/plein
check "sur un disque trop petit, elle échoue" "$(backup)" 1
check "les restes sont effacés, ceux d'avant aussi" "$(rest)" 0; check "la bonne sauvegarde du jour est intacte" "$(sha256sum < "$day")" "$good"
check "le propriétaire est prévenu" "$(told)" 1
backup >/dev/null; check "pas à chaque fois" "$(told)" 1
touch -d '-7 days' $w/sauvegarde-dite; sleep 1; backup >/dev/null; check "mais encore après une semaine" "$(told)" 2
rm $w/sauvegarde-dite; q "PRAGMA wal_checkpoint(truncate)" >/dev/null; cat /dev/zero > $disk/plein2 2>/dev/null
check "disque plein à ras bord : elle échoue" "$(backup)" 1; [ ! -e $w/sauvegarde-dite ]; check "et ne croit pas avoir prévenu" $? 0
rm $disk/plein2; sleep 1; backup >/dev/null; check "elle prévient dès que c'est possible" "$(told)" 3
rm $disk/plein; check "avec de la place, elle réussit" "$(backup)" 0; [ ! -e $w/sauvegarde-dite ]; check "et le prochain échec sera dit tout de suite" $? 0

# The way systemd stops a service: the same signal to every process of it. A compression that never ends, so the signal always comes in time.
mkdir $w/bin; printf '#!/bin/sh\nexec sleep 60\n' > $w/bin/zstd; chmod +x $w/bin/zstd
cut() { # cut <signal>
  PATH=$w/bin:$PATH setsid $w/current/deploy/servitor-backup 2>> $w/dit & local p=$!
  for _ in $(seq 500); do [ "$(rest)" = 0 ] || break; sleep .01; done
  kill "-$1" -- -$p; wait $p 2>/dev/null; echo $?
}
good=$(sha256sum < "$day")
sleep 1; [ "$(cut TERM)" != 0 ]; check "arrêtée en route, elle échoue" $? 0; check "ne laisse rien" "$(rest)" 0; check "et le dit" "$(told)" 4
[ "$(cut KILL)" != 0 ]; check "tuée net, elle échoue" $? 0; [ "$(rest)" != 0 ]; check "et laisse des restes" $? 0
check "la bonne sauvegarde du jour est toujours là" "$(sha256sum < "$day")" "$good"
check "la nuit d'après réussit" "$(backup)" 0; check "et les efface" "$(rest)" 0
[ $bad = 0 ] || cat $w/dit
exit $bad
