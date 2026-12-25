#!/usr/bin/env bash
# Tests sur la machine de développement, sortie courte.
cd "$(dirname "$0")/.." && tools/dev.sh run "blood test $* 2>&1 | grep -vE '^ *\||^ +\||hint:|pass cases|unprepared$|^ +--> |^[0-9]+ \|' | cut -c1-360 | tail -\${N:-45}"
