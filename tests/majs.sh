#!/bin/bash
# À lancer en root sur la machine de développement : cinq mises à jour, une version cassée, une fausse signature,
# un retour en arrière interdit, une restauration. Remet la version de départ à la fin.
. /opt/servitor/current/deploy/lib.sh
start=$(basename "$(readlink -f $OPT/current)"); w=$(mktemp -d); bad=0
trap 'rm -rf $w; [ ! -f $ETC/update.pub.avant ] || mv $ETC/update.pub.avant $ETC/update.pub; rm -f $ETC/update.conf; [ ! -f $ETC/update.conf.avant ] || mv $ETC/update.conf.avant $ETC/update.conf' EXIT
for f in update.pub update.conf; do [ ! -f $ETC/$f ] || mv $ETC/$f $ETC/$f.avant; done
minisign -GWfp $ETC/update.pub -s $w/cle >/dev/null; echo "URL=file://$w/depot" > $ETC/update.conf; mkdir $w/depot; cp -rL $OPT/versions/$start $w/base
make() { # make <version> [cassee|proxy|unite]
  rm -rf $w/v; cp -r $w/base $w/v
  [ "${2:-}" != proxy ] || echo "nimporte quoi" >> $w/v/deploy/haproxy.cfg
  [ "${2:-}" != unite ] || { sed -i 's|^ExecStart=.*|ExecStart=/bin/false|' $w/v/deploy/units/servitor-front.service; cp $w/v/deploy/units/servitor-backup.service $w/v/deploy/units/servitor-neuf.service; }
  [ "${2:-}" != cassee ] || printf '#!/bin/sh\n[ "$1" = version ] && { echo %s >&2; exit 0; }\nexit 1\n' $1 > $w/v/servitor
  local f=servitor-$1-$(uname -m).tar.zst; chmod 700 $w/v; tar --zstd --mtime=@0 -cf $w/depot/$f -C $w/v . # The worst an archive can be.
  echo "$1 $(sha256sum $w/depot/$f | cut -d' ' -f1) $(basename "$(readlink -f $OPT/claude/current)")" > $w/depot/derniere; minisign -Sm $w/depot/derniere -s $w/cle </dev/null >/dev/null
}
at() { [ "$(basename "$(readlink -f $OPT/current)")" = "$1" ] && systemctl is-active -q servitor-gateway && say "ok    $2" || { say "ECHEC $2 : en $(basename "$(readlink -f $OPT/current)")"; bad=1; }; }
q() { sqlite3 -cmd '.timeout 20000' $DB "$1"; }
told=$(q "SELECT coalesce(max(id), 0) FROM outbox WHERE nonce LIKE 'maj-%'")
timer=$(systemctl is-enabled servitor-telemetry.timer 2>/dev/null || true); choice=$(grep telemetry $ETC/servitor.conf || true)
IFS=. read -r a b c <<<"$start"
for i in 1 2 3 4 5; do n=$a.$b.$((c+i)); make $n; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $n "mise à jour $i"; done
last=$n
[ "$(systemctl is-enabled servitor-telemetry.timer 2>/dev/null)" = "$timer" ] && [ "$(grep telemetry $ETC/servitor.conf || true)" = "$choice" ] && say "ok    une mise à jour ne change pas le choix sur le rapport technique" || { say "ECHEC rapport technique"; bad=1; }
[ "$(q "SELECT count(*) FROM outbox WHERE nonce LIKE 'maj-%' AND id > $told")" = 0 ] && say "ok    une mise à jour réussie ne dérange personne" || { say "ECHEC annonce de mise à jour"; bad=1; }
make $a.$b.$((c+6)) cassee; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "la version cassée revient en arrière"
$OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "elle n'est pas retentée"
make $a.$b.$((c+8)) proxy; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "des réglages de proxy illisibles sont refusés"
make $a.$b.$((c+9)) unite; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "un proxy qui ne démarre pas fait revenir en arrière"
[ ! -e /etc/systemd/system/servitor-neuf.service ] && systemctl is-active -q servitor-front && say "ok    rien ne reste de la version refusée" || { say "ECHEC restes"; bad=1; }
make $a.$b.$((c+7)); echo "x" >> $w/depot/derniere; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "une annonce modifiée est refusée"
make $start; $OPT/current/deploy/servitor-update 2>&1 | tail -1 || true; at $last "une ancienne version signée est refusée"
# Since the backup: a memory is erased, a job deleted, a permission taken back, an answer sent and a new message read.
q "INSERT INTO memory(place_id,person_id,scope,body,source,created,updated) VALUES(1,1,'lieu','essai restauration','test',1,1);
INSERT INTO job(place_id,person_id,kind,title,payload,tz,next_at,state,created) VALUES(1,1,'rappel','essai','x','Europe/Paris',9999999999,'active',7);
INSERT INTO allowed VALUES(1,'service:essai',1,1); INSERT INTO message(place_id,person_id,discord_id,author,body,state,at) VALUES(1,1,'essai1','x','avant','vu',1),(990,1,NULL,'système','effacé','vu',1);
INSERT INTO place(id,kind,discord_id,summary) VALUES(990,'dm','essai990','résumé effacé');"
id=$(q "SELECT max(id) FROM memory"); save essai-restauration
q "DELETE FROM memory WHERE id=$id; INSERT INTO tombstone(kind,ref,at) VALUES('memory','$id',1),('message','essai1',1),('lieu','990',2); DELETE FROM message WHERE place_id=990; UPDATE place SET summary='' WHERE id=990; DELETE FROM message WHERE discord_id='essai1'; DELETE FROM job WHERE created=7; DELETE FROM allowed WHERE what='service:essai';
INSERT INTO message(place_id,person_id,discord_id,author,body,state,at) VALUES(1,1,'essai2','x','après','vu',1)"; sent=$(q "SELECT count(*) FROM outbox WHERE state='envoye'")
$OPT/current/deploy/servitor-restore $SAVES/essai-restauration.db.zst 2>&1 | tail -1
got=$(q "SELECT (SELECT count(*) FROM memory WHERE id=$id), (SELECT count(*) FROM job WHERE created=7), (SELECT count(*) FROM allowed WHERE what='service:essai'), (SELECT count(*) FROM message WHERE discord_id='essai1'), (SELECT count(*) FROM message WHERE discord_id='essai2' AND state='vu'), (SELECT count(*) FROM outbox WHERE state='attente'), (SELECT count(*) FROM message WHERE place_id=990), (SELECT count(*) FROM place WHERE id=990 AND summary='')")
[ "$got" = "0|0|0|0|1|0|0|1" ] && say "ok    la restauration ne fait rien revenir et garde les nouveaux messages" || { say "ECHEC restauration : $got"; bad=1; }
q "DELETE FROM message WHERE discord_id='essai2'; DELETE FROM place WHERE id=990; DELETE FROM tombstone WHERE ref IN ('990','essai1')"; rm -f $SAVES/essai-restauration.db.zst
systemctl stop servitor-gateway; rm -rf $OPT/versions/$start; cp -r $w/base $OPT/versions/$start; point $OPT/current $OPT/versions/$start
rm -f $OPT/refusees; for i in 1 2 3 4 5; do rm -rf $OPT/versions/$a.$b.$((c+i)); done; link_units; systemctl restart servitor-front servitor-egress; systemctl start servitor-gateway; at $start "retour à $start"
exit $bad
