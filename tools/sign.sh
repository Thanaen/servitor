#!/usr/bin/env bash
# Signe l'annonce de version de dist/. release.yml l'appelle avec la clé de l'environnement « release ».
# Usage : tools/sign.sh <clé privée minisign>
set -euo pipefail
cd "$(dirname "$0")/.."; read -r v _ < dist/derniere
minisign -Sm dist/derniere -s "$1" -t "servitor $v" -x dist/derniere.minisig </dev/null >/dev/null; echo "signé : $v"
