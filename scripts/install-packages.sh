#!/bin/bash

set -euo pipefail

microcode=auto
if (( $# )); then
    case "$1" in
        --microcode=auto|--microcode=intel|--microcode=amd|--microcode=skip)
            microcode=${1#--microcode=}
            shift
            ;;
    esac
    if (( $# )); then
        echo "Usage: $0 [--microcode=auto|intel|amd|skip]" >&2
        exit 2
    fi
fi

pkg_dir="$HOME/.dotfiles/packages"

if (( EUID == 0 )); then
    echo "Do not run this script as root" >&2
    exit 1
fi
if [[ ! -d "$pkg_dir" ]]; then
    echo "Package directory not found: $pkg_dir" >&2
    exit 1
fi
pkg_dir=$(cd -- "$pkg_dir" && pwd -P)

# Hold this lock through every package transaction; hooks skip instead of waiting.
exec 9<"$pkg_dir"
if flock -n -E 75 9; then
    :
else
    status=$?
    echo "Cannot lock package directory (installation/update may be running)." >&2
    exit "$status"
fi

stage=$(mktemp -d)
cleanup() {
    local status=$?
    rm -rf -- "$stage"
    if (( status != 0 )); then
        echo "Package installation incomplete. Source lists were retained; completed package transactions were not rolled back." >&2
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Capture BOTH lists before pacman or yay bootstrap can trigger the update hook.
for name in pacman.txt aur.txt; do
    if [[ ! -f "$pkg_dir/$name" || ! -r "$pkg_dir/$name" ]]; then
        echo "Missing or unreadable package list: $pkg_dir/$name" >&2
        exit 1
    fi
    cp -- "$pkg_dir/$name" "$stage/$name" 9<&-
done

arch=$(uname -m) || arch=unknown
vendor=unknown
case "$arch" in
    x86_64|amd64|i?86)
        vendor=$(awk -F: '/^vendor_id[[:space:]]*:/ { gsub(/[[:space:]]/, "", $2); print $2; exit }' /proc/cpuinfo) || vendor=unknown
        if [[ $microcode == auto ]]; then
            case "$vendor" in
                GenuineIntel) microcode=intel ;;
                AuthenticAMD) microcode=amd ;;
            esac
        fi
        ;;
    aarch64*|arm*|riscv*|ppc*|powerpc*|s390*|loongarch*|mips*|sparc*)
        case "$microcode" in
            auto|skip) microcode=skip ;;
            *) echo "Cannot select x86 microcode on $arch." >&2; exit 2 ;;
        esac
        ;;
esac
if [[ $microcode == auto ]]; then
    echo "Cannot select microcode for arch=$arch vendor=${vendor:-unknown}. Retry with --microcode=intel, --microcode=amd or --microcode=skip." >&2
    exit 2
fi
echo "CPU arch=$arch vendor=${vendor:-unknown}, microcode=$microcode"
awk '$0 != "intel-ucode" && $0 != "amd-ucode"' "$stage/pacman.txt" > "$stage/official.txt"
if [[ $microcode != skip ]]; then
    printf '%s\n' "$microcode-ucode" >> "$stage/official.txt"
fi

ensure_multilib() {
    local repos reply
    repos=$(pacman-conf --repo-list)
    grep -Fxq multilib <<< "$repos" && return 0

    printf '%s\n' '[multilib] is disabled. This will back up /etc/pacman.conf and enable [multilib].' >&2
    printf 'Proceed and run sudo pacman -Syu (full system upgrade)? [y/N] ' >&2
    if ! read -r reply || [[ ${reply,,} != y && ${reply,,} != yes ]]; then
        echo "Cancelled before package installation." >&2
        return 1
    fi
    sudo bash "$HOME/.dotfiles/lib/enable-multilib.sh"
    sudo pacman -Syu
}

if [[ $arch == x86_64 ]]; then
    ensure_multilib 9<&-
fi

install_yay() {
    if command -v yay >/dev/null 2>&1; then
        return
    fi
    echo "Installing yay..."
    sudo pacman -S --needed --noconfirm base-devel git 9<&-
    git clone https://aur.archlinux.org/yay.git "$stage/yay" 9<&-
    (cd -- "$stage/yay" && makepkg -si --noconfirm) 9<&-
}

echo "Installing packages from fixed input lists; automatic list updates are paused."
if [[ -s "$stage/official.txt" ]]; then
    sudo pacman -S --needed - < "$stage/official.txt" 9<&-
else
    echo "Official package list is empty; skipping."
fi

if [[ -s "$stage/aur.txt" ]]; then
    install_yay
    yay -S --needed - < "$stage/aur.txt" 9<&-
else
    echo "Foreign package list is empty; skipping AUR installation and yay bootstrap."
fi

echo "Package installation completed. Source lists retained; run update-packages.sh separately to refresh them."
