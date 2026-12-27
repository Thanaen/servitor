#!/usr/bin/env bash
# Le numéro de version du commit courant : majeur.mineur de package.blood, puis le nombre de commits. Il demande un clone complet.
# Usage : tools/version.sh [--ecrire]   (--ecrire le met aussi dans les sources, avant de compiler)
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(git rev-parse --is-shallow-repository)" = false ] || { echo "Clone incomplet : le nombre de commits serait faux." >&2; exit 1; }
base=$(sed -nE 's/^ *version: "([0-9]+\.[0-9]+)\.[0-9]+".*/\1/p' package.blood)
[[ $base =~ ^[0-9]+\.[0-9]+$ ]] || { echo "Version illisible dans package.blood." >&2; exit 1; }
v=$base.$(git rev-list --count HEAD)
if [ "${1:-}" = --ecrire ]; then
  sed -i -E "s/^( *version: \")[^\"]+/\1$v/" package.blood
  sed -i -E "s/^(pub const VERSION: str = \")[^\"]+/\1$v/" src/discord/commands.blood
  grep -q "version: \"$v\"" package.blood && grep -q "VERSION: str = \"$v\"" src/discord/commands.blood || { echo "Version non écrite." >&2; exit 1; }
fi
echo "$v"
