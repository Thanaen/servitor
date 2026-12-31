// Ubuntu 24.04 : la plus vieille des distributions servies, donc la glibc avec laquelle on compile.
export const image = 'ubuntu:24.04'

export const egress = [
  'archive.ubuntu.com',
  'security.ubuntu.com',
  'github.com',
  'raw.githubusercontent.com',
  'objects.githubusercontent.com',
  'release-assets.githubusercontent.com',
  'codeload.github.com',
]

/** Blood, à la version fixée par package.blood, et ce qu'il faut pour compiler et jouer les scénarios. */
export const blood = [
  {
    name: 'Paquets',
    // La CI ne sort que sur le port 443.
    run: `sed -i 's|http://|https://|' /etc/apt/sources.list.d/ubuntu.sources
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates curl git python3 python3-aiohttp socat haproxy squid-openssl openssl minisign clang lld shellcheck sqlite3 zstd jq sudo procps`,
  },
  {
    name: 'Blood',
    run: `v=$(sed -nE 's/.*toolchain: "([^"]+)".*/\\1/p' package.blood)
curl --retry 5 --retry-delay 5 -fsSLO "https://github.com/anomalyco/blood/raw/v$v/tools/install/install.sh"
sh install.sh; rm install.sh
BLOOD_TOOLCHAIN=local "$HOME/.blood/bin/blood" toolchain install "$v"
printf '#!/bin/sh\\nBLOOD_TOOLCHAIN=%s exec "%s" "$@"\\n' "$v" "$HOME/.blood/bin/blood" > /usr/local/bin/blood
chmod +x /usr/local/bin/blood
blood pkg fetch`,
  },
]
