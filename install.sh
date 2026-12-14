#!/usr/bin/env bash

set -e

source "$(dirname -- "${BASH_SOURCE[0]}")/lib/install-links.sh"

dotfiles="$HOME/.dotfiles"


if [ "$EUID" -eq 0 ]; then
    echo "Do not run this script as root"
    exit 1
fi


if [ ! -d "$dotfiles" ]; then
    echo "Dotfiles directory not found: $dotfiles"
    exit 1
fi

echo "Starting dotfiles configuration deployment."
echo "Scope: config links, tmux plugins, SSH permissions, user systemd units, pacman hooks and an optional v2rayN link."
echo "Software packages and PAM authentication configuration are separate steps; this script will not install them."
echo


bash "$dotfiles/scripts/verify-hyprland.sh"

# Home files
home_files=(
    ".bashrc"
    ".bash_profile"
    ".gitconfig"
    ".tmux.conf"
    ".zshrc"
    ".zshenv"
)

for file in "${home_files[@]}"; do
    link "$dotfiles/$file" "$HOME/$file"
done

bash "$dotfiles/scripts/install-tmux-plugins.sh"


# Codex instructions
for config in AGENTS.md agents; do
    link "$dotfiles/.codex/$config" "$HOME/.codex/$config"
done


# Agent skills
link "$dotfiles/.agents" "$HOME/.agents"


# XDG rewrites user-dirs.dirs when local directories change.
link "$dotfiles/.config/electron-flags.conf" "$HOME/.config/electron-flags.conf"
user_dirs="$HOME/.config/user-dirs.dirs"
if [[ ! -e "$user_dirs" && ! -L "$user_dirs" ]]; then
    (umask 077; cp -T --no-clobber -- "$dotfiles/.config/user-dirs.dirs" "$user_dirs")
fi
if [[ ! -f "$user_dirs" ]]; then
    printf 'Expected an XDG user directories file: %s\n' "$user_dirs" >&2
    exit 1
fi

# XDG config directories
configs=(
    "sandbox"
    "fcitx5"
    "fontconfig"
    "hypr"
    "kitty"
    "nvim"
    "swaync"
    "waybar"
    "waypaper"
    "rofi"
    "zathura"
    "aria2"
    "tmux-powerline"
    "flameshot"
)

for config in "${configs[@]}"; do
    link "$dotfiles/.config/$config" "$HOME/.config/$config"
done

# aria2 reads its queue at startup, including on a fresh installation.
aria2_queue="$HOME/.config/aria2-session"
if [[ ! -e "$aria2_queue" && ! -L "$aria2_queue" ]]; then
    (umask 077; set -C; : > "$aria2_queue") || [[ -f "$aria2_queue" ]]
fi
if [[ ! -f "$aria2_queue" ]]; then
    printf 'Expected an aria2 queue file: %s\n' "$aria2_queue" >&2
    exit 1
fi

# Preserve any unrelated personal Firejail profiles.
for profile in "$dotfiles/.config/firejail"/sandbox*; do
    link "$profile" "$HOME/.config/firejail/${profile##*/}"
done

# systemd user units
for unit in "$dotfiles/.config/systemd/user"/*; do
    [ -f "$unit" ] || continue

    link "$unit" "$HOME/.config/systemd/user/$(basename "$unit")"
done

link "$dotfiles/.config/systemd/user/tmux.service.d/restore.conf" "$HOME/.config/systemd/user/tmux.service.d/restore.conf"
systemctl --user daemon-reload
systemctl --user enable ssh-agent.service

# ~/.local/bin/scripts
link "$dotfiles/.local/bin/scripts" "$HOME/.local/bin/scripts"


# SSH
mkdir -p "$HOME/.ssh"

link "$dotfiles/.ssh/config" "$HOME/.ssh/config"

chmod 700 "$HOME/.ssh"
chmod 600 "$HOME/.ssh/config"


# v2rayn-bin symlink to /usr/bin
v2rayn_src="/opt/v2rayn-bin/v2rayN"
v2rayn_dst="/usr/bin/v2rayn"

if [[ ! -f "$v2rayn_src" ]]; then
    echo "v2rayn-bin not found at $v2rayn_src, skipping symlink"
elif [[ -L "$v2rayn_dst" && "$v2rayn_dst" -ef "$v2rayn_src" ]]; then
    echo "Already linked: $v2rayn_dst"
elif [[ -e "$v2rayn_dst" || -L "$v2rayn_dst" ]]; then
    printf 'Existing v2rayN command preserved: %s. Skipping optional link.\n' "$v2rayn_dst" >&2
else
    sudo ln -sT -- "$v2rayn_src" "$v2rayn_dst"
    echo "Linked: $v2rayn_dst -> $v2rayn_src"
fi


# pacman hooks
python3 "$dotfiles/lib/install-pacman-hooks.py"



echo
echo "Configuration deployment completed."
echo "Software packages: not installed by this script."
echo "  Separate installer:"
printf '    bash %q\n' "$dotfiles/scripts/install-packages.sh"
echo "Neovim tools and parsers: not initialized by this script."
printf '  First-run setup instructions: %s\n' "$dotfiles/README.md (Neovim 首次初始化)"
echo "PAM authentication configuration: not deployed; this script did not change /etc/pam.d/system-auth."
echo "  Review PAM differences (read-only):"
printf '    python3 %q check\n' "$dotfiles/scripts/install-pam.py"
printf '  PAM application and recovery instructions: %s\n' "$dotfiles/docs/pam-deployment.md"
