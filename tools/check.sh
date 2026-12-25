#!/usr/bin/env bash
# Vérifie tout le code sans l'exécuter, sortie courte.
cd "$(dirname "$0")/.." && tools/dev.sh run "blood check --all-errors 2>&1 | grep -vE '^ *\||^ +--> ' | cut -c1-${W:-330} | head -\${N:-70}"
