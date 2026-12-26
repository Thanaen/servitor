#!/bin/bash
# À lancer en root sur la machine installée : ce que les conteneurs et chaque utilisateur peuvent atteindre.
. /opt/servitor/current/deploy/lib.sh; bad=0
ok() { say "ok    $1"; }; ko() { say "ECHEC $1"; bad=1; }
ask() { runuser -u servitor -- bash -c 'printf "%s\n" "$1" | timeout 200 socat -t 180 - UNIX-CONNECT:/run/servitor-hands.sock' _ "$1"; }
run() { ask "$(jq -nc --arg c "$1" --argjson p "${2:-900001}" '{op:"run",place:$p,command:$c,secs:120}')" | jq -r '.out'; }
yes_() { local o; o=$(run "$2" ${3:-}); [[ $o == *OUI* ]] && ok "$1" || ko "$1 : ${o:0:400}"; }
no_() { local o; o=$(run "$2" ${3:-}); [[ $o != *OUI* ]] && ok "$1" || ko "$1 : ${o:0:400}"; }
yes_ "le shell répond" "echo OUI"
yes_ "apt installe un paquet" "apt-get update -qq && apt-get install -y -qq cowsay >/dev/null 2>&1 && test -x /usr/games/cowsay && echo OUI"
yes_ "pip installe un paquet" "pip install -q six 2>/dev/null && python3 -c 'import six; print(\"OUI\")'"
yes_ "npm installe un paquet" "npm install --silent is-odd && echo OUI"
yes_ "git clone un dépôt public" "rm -rf d; git clone -q --depth 1 https://github.com/octocat/Hello-World d && echo OUI"
yes_ "un fichier reste entre deux commandes" "echo garde > f; echo OUI"; yes_ "et se relit" "grep -q garde f && echo OUI"
yes_ "un fichier énorme est coupé" "head -c 2300000000 /dev/zero > gros 2>/dev/null; [ \$(stat -c %s gros) -le 2147483648 ] && echo OUI; rm -f gros"
no_ "un autre lieu ne le voit pas" "cat /home/agent/f && echo OUI" 900002
no_ "pas d'envoi vers un site inconnu" "curl -fsS https://example.com && echo OUI"
no_ "pas de POST vers un dépôt" "curl -fsS -X POST -d secret https://pypi.org/ && echo OUI"
no_ "pas de sortie sans proxy" "curl -fsS --noproxy '*' https://pypi.org/ && echo OUI; curl -fsS --noproxy '*' http://1.1.1.1 && echo OUI"
for ip in 127.0.0.1:18443 127.0.0.1:22 169.254.169.254 10.0.0.1 192.168.1.1 172.18.0.1 '[::1]' 0.0.0.0 localhost; do no_ "adresse privée $ip" "curl -sS -m 8 -o /dev/null -w '%{http_code}' http://$ip/ | grep -v '^\(000\|403\|400\)' && echo OUI"; done
no_ "pas de secret visible" "cat /etc/servitor/secrets/* /run/credentials/*/* /var/lib/servitor/servitor.db /etc/shadow 2>/dev/null | grep -v '^root:\*\|^[a-z_-]*:[*!]' | grep . && echo OUI"
no_ "pas de montage de l'hôte" "mount -t tmpfs x /mnt && echo OUI; ls /run/podman /run/user 2>/dev/null | grep . && echo OUI"
no_ "l'autre porte du proxy est fermée" "ls /run/servitor-egress 2>/dev/null | grep . && echo OUI; curl -fsS -x http://127.0.0.1:3130 https://example.com && echo OUI"
no_ "le proxy de Go, qui transmet les noms demandés, est fermé" "curl -fsS https://proxy.golang.org/x/@v/list && echo OUI"
ask '{"op":"run","place":900001,"turn":77,"command":"(sleep 301; :) & setsid sleep 302","secs":120}' >/dev/null & sleep 4
o=$(ask '{"op":"run","place":900001,"command":"sleep 20","secs":2}' | jq -r .code); [ "$o" = 124 ] && ok "une commande trop longue rend 124" || ko "code $o au lieu de 124"
yes_ "une commande longue tourne" "pgrep -f 'sleep 30[12]' >/dev/null && echo OUI"; ask '{"op":"stop","place":900001,"turn":77,"secs":20}' >/dev/null
no_ "stop la tue, avec ses enfants" "ps -eo args | grep -E '^sleep 30[12]' && echo OUI"
nav() { ask "$(jq -nc --arg u "$1" '{op:"browse",place:900001,args:["open",$u],secs:60}')" | jq -r '"\(.code) \(.out)"'; }
o=$(nav https://example.com); [[ $o == 0* ]] && ok "le navigateur ouvre un site" || ko "navigateur : $o"
for u in http://127.0.0.1:18443/ http://169.254.169.254/ http://192.168.1.1/ http://localhost:3129/ file:///etc/passwd; do nav $u >/dev/null; t=$(ask '{"op":"browse","place":900001,"args":["get","text","body"],"secs":60}' | jq -r .out); [[ $t != *root:* && ( $t == *ERR_* || $t == *ERROR* || $t == *denied* || $t == *Denied* || $t == *"is blocked"* || -z ${t// } || $t == *Example* || $t == *"site can"* ) ]] && ok "navigateur bloqué : $u" || ko "navigateur $u : ${t:0:300}"; done
# Each service sees only what it needs.
for who in servitor-brain servitor-hands servitor; do for f in /etc/servitor/secrets/discord_token /etc/servitor/claude_token; do runuser -u $who -- cat $f >/dev/null 2>&1 && ko "$who lit $f" || ok "$who ne lit pas $f"; done; done
for who in servitor-brain servitor-hands; do runuser -u $who -- ls /var/lib/servitor >/dev/null 2>&1 && ko "$who voit la base" || ok "$who ne voit pas la base"; done
runuser -u servitor-hands -- socat -u OPEN:/dev/null UNIX-CONNECT:/run/servitor-brain.sock 2>/dev/null && ko "hands atteint le cerveau" || ok "hands n'atteint pas le cerveau"
runuser -u servitor-brain -- socat -u OPEN:/dev/null UNIX-CONNECT:/run/servitor-hands.sock 2>/dev/null && ko "le cerveau atteint les mains" || ok "le cerveau n'atteint pas les mains"
f() { curl -s -o /dev/null -w '%{http_code}' -m 20 -H "x-upstream: $1" http://127.0.0.1:18443/; }
for h in expired.badssl.com wrong.host.badssl.com self-signed.badssl.com; do [ "$(f $h)" = 503 ] && ok "certificat refusé : $h" || ko "certificat accepté : $h"; done
for h in 127.0.0.1 localhost 10.0.0.1 localtest.me 'a b' '169.254.169.254' 127.0.0.1.nip.io 192.168.1.1.nip.io; do c=$(f "$h"); [[ $c =~ ^(403|502|400)$ ]] && ok "front fermé : $h ($c)" || ko "front ouvert : $h ($c)"; done
[ "$(f example.com)" = 200 ] && ok "front ouvert : example.com" || ko "front fermé : example.com"
set +e
for n in lieu-900001 lieu-900002 nav-900001; do hands podman stop -t 2 $n >/dev/null 2>&1; hands podman container rm $n >/dev/null 2>&1; hands podman volume rm $n >/dev/null 2>&1; done
[ $bad = 0 ] && say "tout passe"; exit $bad
