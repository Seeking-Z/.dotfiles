#!/usr/bin/env bash
set -eu
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export DOTFILES_VERIFY_HYPRLAND=1
exec Hyprland --verify-config --config "${1:-$root/.config/hypr/hyprland.lua}"
