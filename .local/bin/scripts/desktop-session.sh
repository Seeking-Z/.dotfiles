#!/usr/bin/env bash
# Desktop login and lifecycle glue; window capture and placement are upstream.
set -euo pipefail

tool="$HOME/.local/share/desktop-session/upstream/bin/omarchy-last-session"
state="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-last-session"

require_tool() {
    if [[ ! -x "$tool" ]]; then
        printf 'Desktop restore is not installed. Run install-desktop-session.sh.\n' >&2
        return 1
    fi
}

lock_session() {
    : "${XDG_RUNTIME_DIR:?Run this inside the Hyprland session}"
    : "${HYPRLAND_INSTANCE_SIGNATURE:?Run this inside the Hyprland session}"
    prepared="$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/desktop-session-prepared"
    exec 9>"$XDG_RUNTIME_DIR/desktop-session.lock"
    flock -w 30 9
}

prepare() {
    require_tool || return
    lock_session || return
    [[ ! -e "$prepared" ]] || return 0
    systemctl --user stop desktop-autosave.service || return
    "$tool" shutdown || return
    touch "$prepared"
}

resume() {
    lock_session || return
    rm -f -- "$prepared" || return
    systemctl --user start desktop-autosave.service
}

thaw() {
    lock_session || return
    local intent="$prepared.autosave"
    [[ -f "$intent" ]] || return 0
    local action
    IFS= read -r action < "$intent" || return 1
    case "$action" in
        restart) systemctl --user start desktop-autosave.service || return ;;
        keep-stopped) ;;
        *) printf 'Invalid autosave recovery marker: %s\n' "$intent" >&2; return 1 ;;
    esac
    rm -f -- "$prepared" || return
    rm -- "$intent"
}

validate_snapshot() {
    python3 - "$1" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as stream:
    snapshot = json.load(stream)
if not isinstance(snapshot, dict) or not isinstance(snapshot.get("windows"), list):
    raise SystemExit("Invalid desktop snapshot; autosave remains stopped")
PY
}

freeze() {
    lock_session || return
    [[ ! -e "$prepared" ]] || return 0
    # Record ownership before stop: even a timeout or a failed copy needs thaw.
    local intent="$prepared.autosave" previous action
    if [[ ! -e "$intent" ]]; then
        previous=$(systemctl --user show --property=ActiveState --value desktop-autosave.service) || return
        case "$previous" in
            active|activating|reloading|refreshing) action=restart ;;
            inactive|failed|deactivating|maintenance) action=keep-stopped ;;
            *) printf 'Unknown autosave state: %s\n' "$previous" >&2; return 1 ;;
        esac
        printf '%s\n' "$action" > "$intent.tmp" || return
        mv -T -- "$intent.tmp" "$intent" || return
    fi
    systemctl --user stop desktop-autosave.service || return
    # Chrome may already have exited on the SAME logind signal. Never replace
    # the pre-shutdown snapshot with a new enumeration of closing windows.
    validate_snapshot "$state/session.json" || return
    local copy
    copy=$(mktemp "$state/.shutdown.XXXXXX") || return
    if ! cp -- "$state/session.json" "$copy" || ! mv -fT -- "$copy" "$state/last-shutdown.json"; then
        rm -f -- "$copy"
        return 1
    fi
    touch "$prepared" || return
    printf 'Preserved the automatic desktop snapshot before shutdown\n'
}

sync_environment() {
    : "${WAYLAND_DISPLAY:?Run inside the current Wayland session}"
    : "${HYPRLAND_INSTANCE_SIGNATURE:?Run inside the current Hyprland session}"
    local -a names=(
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
    local name
    local -a present=() absent=()
    for name in "${names[@]}"; do
        if [[ -v "$name" ]]; then present+=("$name"); else absent+=("$name"); fi
    done
    if (( ${#absent[@]} )); then
        systemctl --user unset-environment "${absent[@]}" || return
    fi
    dbus-update-activation-environment --systemd "${present[@]}" DOTFILES_TMUX_DESKTOP_READY=1 || return

    # A tmux server may survive a graphical logout. Refresh future panes too.
    if tmux has-session -t '=main' 2>/dev/null; then
        for name in "${present[@]}"; do
            tmux set-environment -g "$name" "${!name}" \; set-environment -t '=main' "$name" "${!name}" || return
        done
        for name in "${absent[@]}"; do
            tmux set-environment -gu "$name" \; set-environment -u -t '=main' "$name" || return
        done
    fi
}

# Sourceable helpers allow filesystem/lifecycle regression tests without a GUI.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return; fi

case "${1:-}" in
    sync-environment)
        sync_environment
        ;;
    boot)
        require_tool
        # BindsTo pulls in the standard target; it forbids direct manual start.
        systemctl --user start desktop-shutdown.service
        systemctl --user start desktop-autosave.service
        ;;
    restore)
        require_tool
        if [[ -f "$state/session.json" ]]; then
            # Reject a corrupt snapshot before enabling the writer. Upstream
            # otherwise treats unreadable JSON as an empty successful restore.
            validate_snapshot "$state/session.json"
            exec "$tool" restore --login
        fi
        ;;
    prepare)
        prepare
        ;;
    freeze)
        freeze
        ;;
    thaw)
        thaw
        ;;
    resume)
        resume
        ;;
    logout)
        # Configs may be deployed before the optional dependency is installed.
        # Retain a working exit in that case, with the diagnostic above.
        if ! require_tool; then
            exec hyprctl dispatch 'hl.dsp.exit()'
        fi
        if ! prepare; then
            resume
            exit 1
        fi
        if hyprctl dispatch 'hl.dsp.exit()'; then exit 0; fi
        resume
        exit 1
        ;;
    *)
        printf 'Usage: %s {sync-environment|boot|restore|prepare|freeze|thaw|resume|logout}\n' "$0" >&2
        exit 2
        ;;
esac
