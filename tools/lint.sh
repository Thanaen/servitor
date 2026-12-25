#!/usr/bin/env bash
# Linter de Blood, bloquant. Usage : tools/lint.sh [--accepter]
# Les remarques déjà relues et gardées exprès sont comptées dans tools/lint-acceptes.txt : une de plus fait échouer.
set -euo pipefail
cd "$(dirname "$0")/.."
brut=$(blood lint --dead --format=compact 2>&1 </dev/null) || true
grep -q '^total: [0-9]* dead\|^dead' <<< "$brut" || { echo "$brut" | tail -20; exit 1; }
if grep -q '^total: [1-9]' <<< "$brut"; then echo "$brut" | sed -n '/^dead (/,$p'; exit 1; fi
vus=$(sed -nE 's/.* lint\[([a-z_]+)\] \(([^)]*)\).*/\1 \2/p' <<< "$brut" | sort | uniq -c | sed -E 's/^ +//')
if [ "${1:-}" = --accepter ]; then printf '%s\n' "$vus" > tools/lint-acceptes.txt; echo "Liste écrite."; exit; fi
if nouveaux=$(awk 'NR==FNR { n=$1; $1=""; ok[$0]=n; next } { n=$1; $1=""; if (n > ok[$0]+0) { print n, $0; bad=1 } } END { exit !bad }' tools/lint-acceptes.txt - <<< "$vus"); then
  echo "Remarques nouvelles :"; echo "$nouveaux"; grep 'lint\[' <<< "$brut" | grep -F -f <(sed -E 's/^[0-9]+ +[a-z_]+ (.*)$/(\1)/' <<< "$nouveaux") | cut -c1-400; exit 1
fi
echo "lint : rien de nouveau"
