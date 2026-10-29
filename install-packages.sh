#!/bin/bash

set -euo pipefail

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
if [[ -s "$stage/pacman.txt" ]]; then
    sudo pacman -S --needed - < "$stage/pacman.txt" 9<&-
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
