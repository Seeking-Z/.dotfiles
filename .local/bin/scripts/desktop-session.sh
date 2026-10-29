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

prepare() {
    require_tool
    : "${XDG_RUNTIME_DIR:?Run this inside the Hyprland session}"
    : "${HYPRLAND_INSTANCE_SIGNATURE:?Run this inside the Hyprland session}"
    prepared="$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/desktop-session-prepared"
    exec 9>"$XDG_RUNTIME_DIR/desktop-session.lock"
    flock -w 30 9
    [[ ! -e "$prepared" ]] || return 0
    systemctl --user stop desktop-autosave.service
    if ! "$tool" shutdown; then
        systemctl --user start desktop-autosave.service
        return 1
    fi
    touch "$prepared"
}

case "${1:-}" in
    boot)
        if ! require_tool; then
            kitty -e tmux new-session -A -s main &
            exit 1
        fi
        vars=()
        for name in WAYLAND_DISPLAY DISPLAY HYPRLAND_INSTANCE_SIGNATURE XDG_CURRENT_DESKTOP XDG_RUNTIME_DIR XDG_CONFIG_HOME XDG_STATE_HOME XDG_CACHE_HOME DBUS_SESSION_BUS_ADDRESS; do
            [[ ! -v "$name" ]] || vars+=("$name")
        done
        systemctl --user import-environment "${vars[@]}"
        systemctl --user start hyprland-session.target
        systemctl --user start desktop-autosave.service
        ;;
    restore)
        require_tool
        if [[ -f "$state/session.json" ]]; then
            # Reject a corrupt snapshot before enabling the writer. Upstream
            # otherwise treats unreadable JSON as an empty successful restore.
            python3 - "$state/session.json" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as stream:
    snapshot = json.load(stream)
if not isinstance(snapshot, dict) or not isinstance(snapshot.get("windows"), list):
    raise SystemExit("Invalid desktop snapshot; autosave remains stopped")
PY
            exec "$tool" restore --login
        fi
        # First installation only. An intentionally saved empty desktop stays empty.
        kitty -e tmux new-session -A -s main &
        ;;
    logout|reboot|poweroff)
        action="$1"
        # Configs may be deployed before the optional dependency is installed.
        # Retain a working exit in that case, with the diagnostic above.
        if ! require_tool; then
            if [[ "$action" == logout ]]; then
                exec hyprctl dispatch 'hl.dsp.exit()'
            fi
            exec systemctl "$action"
        fi
        prepare
        if [[ "$action" == logout ]]; then
            if hyprctl dispatch 'hl.dsp.exit()'; then exit 0; fi
        elif systemctl "$action"; then
            exit 0
        fi
        # A rejected power request must not leave automatic saving disabled.
        rm -f -- "$prepared"
        systemctl --user start desktop-autosave.service
        exit 1
        ;;
    *)
        printf 'Usage: %s {boot|restore|logout|reboot|poweroff}\n' "$0" >&2
        exit 2
        ;;
esac
