#!/usr/bin/env bash
# Share this login's desktop environment with user services and tmux.
set -euo pipefail

: "${WAYLAND_DISPLAY:?Run inside the current Wayland session}"
: "${HYPRLAND_INSTANCE_SIGNATURE:?Run inside the current Hyprland session}"
declare -a names=(
    WAYLAND_DISPLAY DISPLAY XAUTHORITY HYPRLAND_INSTANCE_SIGNATURE
    XDG_CURRENT_DESKTOP XDG_SESSION_DESKTOP XDG_SESSION_TYPE XDG_SESSION_ID
    XDG_RUNTIME_DIR XDG_CONFIG_HOME XDG_STATE_HOME XDG_CACHE_HOME XDG_DATA_HOME
    DBUS_SESSION_BUS_ADDRESS SSH_AUTH_SOCK
    PIPEWIRE_REMOTE PULSE_SERVER PULSE_SINK PULSE_SOURCE
    GTK_IM_MODULE QT_IM_MODULE XMODIFIERS SDL_IM_MODULE
    XCURSOR_THEME XCURSOR_SIZE HYPRCURSOR_THEME HYPRCURSOR_SIZE
    LIBVA_DRIVER_NAME __GLX_VENDOR_LIBRARY_NAME NVD_BACKEND
    GDK_BACKEND QT_QPA_PLATFORM SDL_VIDEODRIVER MOZ_ENABLE_WAYLAND
)
declare -a present=() absent=()
for name in "${names[@]}"; do
    if [[ -v "$name" ]]; then present+=("$name"); else absent+=("$name"); fi
done
if (( ${#absent[@]} )); then
    systemctl --user unset-environment "${absent[@]}"
fi
dbus-update-activation-environment --systemd "${present[@]}" DOTFILES_TMUX_DESKTOP_READY=1

# New sessions inherit the server environment. Surviving sessions can override it.
sync_tmux_environment() {
    local name
    for name in "${present[@]}"; do
        tmux set-environment "$@" "$name" "${!name}" || return 1
    done
    for name in "${absent[@]}"; do
        tmux set-environment -u "$@" "$name" || return 1
    done
}

if sessions=$(tmux list-sessions -F '#{session_id}' 2>/dev/null); then
    sync_tmux_environment -g
    while IFS= read -r session; do
        [[ -n $session ]] || continue
        # A session may close while the login is in progress.
        if ! sync_tmux_environment -t "$session" && tmux has-session -t "$session" 2>/dev/null; then
            exit 1
        fi
    done <<< "$sessions"
fi
