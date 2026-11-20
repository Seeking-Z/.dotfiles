#!/usr/bin/env bash
# Lifecycle glue only; all window capture, matching and placement is upstream.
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

# Sourceable helpers allow filesystem/lifecycle regression tests without a GUI.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then return; fi

case "${1:-}" in
    boot)
        require_tool
        vars=()
        for name in WAYLAND_DISPLAY DISPLAY HYPRLAND_INSTANCE_SIGNATURE XDG_CURRENT_DESKTOP XDG_RUNTIME_DIR XDG_CONFIG_HOME XDG_STATE_HOME XDG_CACHE_HOME DBUS_SESSION_BUS_ADDRESS; do
            [[ ! -v "$name" ]] || vars+=("$name")
        done
        systemctl --user import-environment "${vars[@]}"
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
        printf 'Usage: %s {boot|restore|prepare|freeze|thaw|resume|logout}\n' "$0" >&2
        exit 2
        ;;
esac
