#!/usr/bin/env bash
# Pinned dependency and session units. Does not restore/close current apps.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$root/lib/install-links.sh"
source "$root/lib/desktop-session-patch.sh"
revision=51b723c1ced497ee74c2074958234e7ecabbbde4
upstream="$HOME/.local/share/desktop-session/upstream"

python3 -c 'from gi.repository import Gio, GLib' || {
    printf 'Install python-gobject first.\n' >&2
    exit 1
}

if [[ -e "$upstream" ]]; then
    [[ "$(git -C "$upstream" rev-parse HEAD)" == "$revision" ]] || {
        printf 'Existing upstream checkout is not the pinned revision %s; leaving it untouched.\n' "$revision" >&2
        exit 1
    }
else
    mkdir -p -- "$(dirname -- "$upstream")"
    git clone https://github.com/asmyshlyaev177/omarchy-last-session.git "$upstream"
    git -C "$upstream" checkout --detach "$revision"
fi

apply_desktop_session_patch "$upstream" "$root/patches/desktop-session/chrome-video-driver.patch"

link "$root/.config/omarchy/last-session.ini" "$HOME/.config/omarchy/last-session.ini"
for unit in desktop-restore.service desktop-autosave.service desktop-shutdown.service; do
    link "$root/.config/systemd/user/$unit" "$HOME/.config/systemd/user/$unit"
done
link "$root/.config/systemd/user/tmux.service.d/restore.conf" "$HOME/.config/systemd/user/tmux.service.d/restore.conf"
link "$root/.local/bin/scripts" "$HOME/.local/bin/scripts"
systemctl --user daemon-reload
printf 'Installed pinned desktop restore; next Hyprland login activates it.\n'
