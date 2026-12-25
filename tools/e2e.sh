#!/usr/bin/env bash
# Compile puis joue les scénarios de bout en bout sur la machine de développement. Détails dans dist/e2e.txt.
cd "$(dirname "$0")/.." && mkdir -p dist
tools/dev.sh run "set -e; mkdir -p dist; blood build --release -o dist/servitor; timeout 900 python3 tests/e2e/run.py dist/servitor $*" > dist/e2e.txt 2>&1
grep -vE '^  #[0-9]+ 0x|^(Exec|Spawn|Conn|Comm|Listen|Child)' dist/e2e.txt | cut -c1-900 | head -${N:-90}
