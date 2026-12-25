#!/usr/bin/env bash
# Usage: tools/dev.sh sync | run 'commande' | root 'commande' (depuis Git Bash, vers la machine Kiri servitor-dev)
set -euo pipefail
export MSYS_NO_PATHCONV=1
K="$LOCALAPPDATA/Kiri/bin/kiri.exe"
M=${SERVITOR_MACHINE:-servitor-dev}
here="$(cd "$(dirname "$0")/.." && pwd)"
sync() {
  tar czf - -C "$here" --exclude=.git --exclude=.blood --exclude=dist . |
    "$K" machine shell "$M" -- sh -c 'mkdir -p /home/dev/servitor && cd /home/dev/servitor && find . -mindepth 1 -maxdepth 1 ! -name .blood ! -name dist ! -name package.lock -exec rm -rf {} + && tar xzf - --no-same-owner && chown -R dev:dev /home/dev/servitor'
}
case "$1" in
  sync) sync ;;
  run) sync; printf '%s' "$2" | "$K" machine shell "$M" -- sh -c 'cat > /tmp/dev-cmd.sh; chmod 644 /tmp/dev-cmd.sh; runuser -l dev -c "export PATH=\$HOME/.blood/bin:\$PATH; cd ~/servitor && bash /tmp/dev-cmd.sh"' ;;
  root) printf '%s' "$2" | "$K" machine shell "$M" -- sh -c 'cat > /tmp/root-cmd.sh; bash /tmp/root-cmd.sh' ;;
esac
