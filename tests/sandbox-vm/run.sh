#!/usr/bin/env bash
# Boot the installed Arch kernel with a throwaway RAM root and no network adapter.
set -euo pipefail
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
root=$tmp/root
mkdir -p "$root"/{usr/{lib,bin},run,proc,sys,dev,tmp,root,var,etc,modules}
for name in bin lib lib64 sbin; do ln -s "usr/${name%64}" "$root/$name"; done
ln -s lib "$root/usr/lib64"
for cmd in bash mount insmod; do
    cp -L /usr/bin/$cmd "$root/usr/bin"
    ldd /usr/bin/$cmd | awk '/=> \//{print $3}' | while read -r lib; do cp -L "$lib" "$root/usr/lib/"; done
done
for mod in $(modprobe --show-depends 9pnet_virtio; modprobe --show-depends 9p); do
    [[ $mod == /* ]] && cp "$mod" "$root/modules/"
done
cp tests/sandbox-vm/init "$root/init"
cp tests/sandbox-vm/*.py "$root/"
if [[ -d system/sandbox ]]; then cp -r system/sandbox "$root/"; fi
(cd "$root" && find . -print0 | cpio --quiet -o -0 --owner=0:0 -H newc > "$tmp/boot")
timeout 240 qemu-system-x86_64 -accel tcg -cpu max -smp 2 -m 768 -nodefaults -display none \
    -serial stdio -no-reboot -kernel "/usr/lib/modules/$(uname -r)/vmlinuz" -initrd "$tmp/boot" \
    -append 'console=ttyS0 quiet panic=1 nokaslr' \
    -virtfs local,path=/usr,security_model=none,mount_tag=usr,readonly=on | tee "$tmp/log"
grep -q '^PASS sandbox-vm' "$tmp/log"
