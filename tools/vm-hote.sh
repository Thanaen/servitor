#!/bin/bash
# Crée sur un serveur existant une machine virtuelle réservée à servitor. Peut être relancé sans risque.
#   sudo bash vm-hote.sh "<clé SSH publique>"
# La machine virtuelle n'atteint ni les services locaux du serveur, ni ses réseaux privés. SSH : 127.0.0.5:2222.
# Un service du serveur peut lui parler par vsock : la machine virtuelle a le numéro 77, le serveur le numéro 2.
# Pour tout enlever : systemctl disable --now servitor-vm; rm -r /var/lib/servitor-vm /etc/systemd/system/servitor-vm.service; userdel servitor-vm
set -euo pipefail
cle=${1:?clé SSH publique attendue}; d=/var/lib/servitor-vm; img=noble-server-cloudimg-amd64.img; src=https://cloud-images.ubuntu.com/noble/current
[ -c /dev/kvm ] || { echo "Pas de virtualisation ici."; exit 1; }
export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l
if ! command -v qemu-system-x86_64 >/dev/null || ! command -v cloud-localds >/dev/null; then apt-get update -qq; apt-get install -y -qq --no-install-recommends qemu-system-x86 qemu-utils cloud-image-utils ovmf >/dev/null; fi
id servitor-vm >/dev/null 2>&1 || useradd -r -d $d -s /usr/sbin/nologin -G kvm servitor-vm
install -d -m 700 -o servitor-vm -g servitor-vm $d
if [ ! -f $d/disque.qcow2 ]; then
  t=$(mktemp -d -p /var/tmp); trap 'rm -rf "$t"' EXIT
  curl -fsSL -o "$t/$img" $src/$img; curl -fsSL -o "$t/SHA256SUMS" $src/SHA256SUMS
  (cd "$t"; grep " \*$img\$" SHA256SUMS | sha256sum -c --quiet)
  qemu-img convert -O qcow2 "$t/$img" "$t/disque.qcow2"; qemu-img resize -q "$t/disque.qcow2" 10G
  printf '#cloud-config\nhostname: servitor\nssh_pwauth: false\nssh_authorized_keys: ["%s"]\ngrowpart: {mode: auto, devices: ["/"]}\nswap: {filename: /swap.img, size: 1G}\n' "$cle" > "$t/user"
  printf 'instance-id: servitor-1\nlocal-hostname: servitor\n' > "$t/meta"
  printf 'version: 2\nethernets:\n  n: {match: {name: "e*"}, dhcp4: true, dhcp4-overrides: {use-dns: false}, nameservers: {addresses: [1.1.1.1, 9.9.9.9]}}\n' > "$t/net"
  cloud-localds -N "$t/net" "$t/graine.img" "$t/user" "$t/meta"
  install -m 600 -o servitor-vm -g servitor-vm "$t/graine.img" "$t/disque.qcow2" $d/
fi
cat > $d/eteindre.py <<'P'
import os, socket, sys, time
s = socket.socket(socket.AF_UNIX); s.settimeout(10); s.connect(os.path.dirname(os.path.abspath(__file__)) + "/qmp"); f = s.makefile("rw")
f.readline()
for c in ("qmp_capabilities", "system_powerdown"): f.write('{"execute":"%s"}\n' % c); f.flush(); print(f.readline().strip())
for _ in range(100):
    try: os.kill(int(sys.argv[1]), 0)
    except ProcessLookupError: break
    time.sleep(1)
P
modprobe vhost_vsock; echo vhost_vsock > /etc/modules-load.d/servitor-vm.conf
cat > /etc/systemd/system/servitor-vm.service <<U
[Unit]
Description=Machine virtuelle de servitor
After=network-online.target
Wants=network-online.target
[Service]
User=servitor-vm
ExecStart=/usr/bin/qemu-system-x86_64 -name servitor -enable-kvm -cpu host -smp 2 -m 3072 -display none -serial none -monitor none -qmp unix:$d/qmp,server,nowait -drive file=$d/disque.qcow2,if=virtio,discard=unmap,detect-zeroes=unmap -drive file=$d/graine.img,if=virtio,format=raw,readonly=on -netdev user,id=n,ipv6=off,hostfwd=tcp:127.0.0.5:2222-:22 -device vhost-vsock-pci,guest-cid=77 -device virtio-net-pci,netdev=n -device virtio-rng-pci
ExecStop=/usr/bin/python3 $d/eteindre.py \$MAINPID
TimeoutStopSec=120
Restart=always
RestartSec=10
MemoryMax=4G
CPUWeight=50
IPAddressAllow=127.0.0.5
IPAddressDeny=localhost link-local 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 100.64.0.0/10 fc00::/7
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=$d
[Install]
WantedBy=multi-user.target
U
systemctl daemon-reload; systemctl enable -q --now servitor-vm; echo "Machine virtuelle lancée."
