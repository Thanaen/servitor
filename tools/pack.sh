#!/usr/bin/env bash
# Sur Linux : compile et range l'archive d'une version dans dist/. Usage : tools/pack.sh
set -euo pipefail
cd "$(dirname "$0")/.."; blood build --release -o dist/servitor >/dev/null
v=$(dist/servitor version 2>&1); f=servitor-$v-$(uname -m).tar.zst; d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
chmod 755 "$d"; cp dist/servitor LICENSE "$d/"; cp -r deploy "$d/deploy"; chmod 755 "$d"/deploy/servitor-* "$d/deploy/install.sh"; chmod 644 "$d"/deploy/servitor.conf
tar --zstd --sort=name --owner=0 --group=0 --mtime=@0 -cf "dist/$f" -C "$d" .
. <(grep ^CLAUDE_VERSION_DEFAULT deploy/lib.sh)
echo "$v $(sha256sum "dist/$f" | cut -d' ' -f1) $CLAUDE_VERSION_DEFAULT" > dist/derniere
echo "dist/$f"
