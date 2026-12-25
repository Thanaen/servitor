#!/usr/bin/env bash
# Compile, empaquette et installe la version courante sur la machine de développement.
set -e; cd "$(dirname "$0")/.."
tools/dev.sh run 'rm -f dist/servitor-*; tools/pack.sh'
tools/dev.sh root 'rm -rf /root/inst; mkdir /root/inst; tar --zstd -xf /home/dev/servitor/dist/servitor-*-x86_64.tar.zst -C /root/inst; CACHE= bash /root/inst/deploy/install.sh 2>&1 | grep -v "debconf\|^npm" | tail -30'
