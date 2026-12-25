#!/usr/bin/env bash
# Signe l'annonce de version de dist/. La clé privée ne quitte pas la machine qui signe.
# Usage : tools/sign.sh <clé privée minisign>
set -euo pipefail
cd "$(dirname "$0")/.."; read -r v _ < dist/derniere
minisign -Sm dist/derniere -s "$1" -t "servitor $v" -x dist/derniere.minisig </dev/null >/dev/null; echo "signé : $v"
