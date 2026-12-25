#!/usr/bin/env bash
# Teste, compile, signe sur la machine de développement et publie sur GitHub. La clé privée ne quitte pas cette machine.
set -euo pipefail
cd "$(dirname "$0")/.."; [ -z "$(git status --porcelain)" ] || { echo "Des changements ne sont pas commités."; exit 1; }
v=$(sed -nE 's/.*version: "([^"]+)".*/\1/p' package.blood | head -1)
grep -q "VERSION: str = \"$v\"" src/discord/commands.blood || { echo "VERSION et package.blood diffèrent."; exit 1; }
tools/dev.sh run "set -e; tools/lint.sh; blood test 2>&1 | tail -1; rm -rf dist; mkdir dist; tools/pack.sh; python3 tests/e2e/run.py dist/servitor | tail -1"
tools/dev.sh root "cd /home/dev/servitor && tools/sign.sh /root/cles/servitor.key && minisign -Vqm dist/derniere -p deploy/update.pub"
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
export MSYS_NO_PATHCONV=1; "$LOCALAPPDATA/Kiri/bin/kiri.exe" machine shell "${SERVITOR_MACHINE:-servitor-dev}" -- tar cf - -C /home/dev/servitor/dist derniere derniere.minisig "servitor-$v-x86_64.tar.zst" | tar xf - -C "$d"
unset MSYS_NO_PATHCONV
git push -q origin HEAD:main; gh release create "v$v" "$d"/* --title "servitor $v" --generate-notes --target "$(git rev-parse HEAD)"
