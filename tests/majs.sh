#!/bin/bash
# À lancer en root sur la machine de développement : cinq mises à jour, une version cassée, une fausse signature,
# un retour en arrière interdit, une restauration. Remet la version de départ à la fin.
. /opt/servitor/current/deploy/lib.sh
start=$(basename "$(readlink -f $OPT/current)"); w=$(mktemp -d); bad=0
trap 'rm -rf $w; [ ! -f $ETC/update.pub.avant ] || mv $ETC/update.pub.avant $ETC/update.pub; [ ! -f $ETC/update.conf.avant ] || mv $ETC/update.conf.avant $ETC/update.conf' EXIT
for f in update.pub update.conf; do [ ! -f $ETC/$f ] || mv $ETC/$f $ETC/$f.avant; done
minisign -GWfp $ETC/update.pub -s $w/cle >/dev/null; echo "URL=file://$w/depot" > $ETC/update.conf; mkdir $w/depot; cp -rL $OPT/versions/$start $w/base
make() { # make <version> [cassée]
  rm -rf $w/v; cp -r $w/base $w/v; [ -z "${2:-}" ] || printf '#!/bin/sh\n[ "$1" = version ] && { echo %s >&2; exit 0; }\nexit 1\n' $1 > $w/v/servitor
  local f=servitor-$1-$(uname -m).tar.zst; tar --zstd -cf $w/depot/$f -C $w/v .
  echo "$1 $(sha256sum $w/depot/$f | cut -d' ' -f1) $(basename "$(readlink -f $OPT/claude/current)")" > $w/depot/derniere; minisign -Sm $w/depot/derniere -s $w/cle </dev/null >/dev/null
}
at() { [ "$(basename "$(readlink -f $OPT/current)")" = "$1" ] && systemctl is-active -q servitor-gateway && say "ok    $2" || { say "ECHEC $2 : en $(basename "$(readlink -f $OPT/current)")"; bad=1; }; }
IFS=. read -r a b c <<<"$start"
for i in 1 2 3 4 5; do n=$a.$b.$((c+i)); make $n; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $n "mise à jour $i"; done
last=$n
make $a.$b.$((c+6)) cassee; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "la version cassée revient en arrière"
$OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "elle n'est pas retentée"
make $a.$b.$((c+7)); echo "x" >> $w/depot/derniere; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "une annonce modifiée est refusée"
make $start; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "une ancienne version signée est refusée"
q() { sqlite3 -cmd '.timeout 20000' $DB "$1"; }
q "INSERT INTO memory(place_id,person_id,scope,body,source,created,updated) VALUES(1,1,'lieu','essai restauration','test',1,1)"; id=$(q "SELECT max(id) FROM memory"); save essai-restauration
q "DELETE FROM memory WHERE id=$id; INSERT INTO tombstone(kind,ref,at) VALUES('memory','$id',1)"; sent=$(q "SELECT count(*) FROM outbox WHERE state='envoye'")
$OPT/current/deploy/servitor-restore $SAVES/essai-restauration.db.zst 2>&1 | tail -1
[ "$(q "SELECT count(*) FROM memory WHERE id=$id")" = 0 ] && [ "$(q "SELECT count(*) FROM outbox WHERE state='attente'")" = 0 ] && say "ok    la restauration garde les effacements et ne renvoie rien" || { say "ECHEC restauration"; bad=1; }
rm -f $SAVES/essai-restauration.db.zst
systemctl stop servitor-gateway; rm -rf $OPT/versions/$start; cp -r $w/base $OPT/versions/$start; point $OPT/current $OPT/versions/$start
rm -f $OPT/refusees; for i in 1 2 3 4 5; do rm -rf $OPT/versions/$a.$b.$((c+i)); done; systemctl daemon-reload; systemctl start servitor-gateway; at $start "retour à $start"
exit $bad
