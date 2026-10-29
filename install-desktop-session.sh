#!/usr/bin/env bash
# Optional, pinned dependency. Does not restore/close apps in the current desktop.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$root/lib/install-links.sh"
revision=51b723c1ced497ee74c2074958234e7ecabbbde4
upstream="$HOME/.local/share/desktop-session/upstream"

if [[ -e "$upstream" ]]; then
    [[ "$(git -C "$upstream" rev-parse HEAD)" == "$revision" ]] || {
        printf 'Existing upstream checkout is not the pinned revision %s; leaving it untouched.\n' "$revision" >&2
        exit 1
    }
    [[ -z "$(git -C "$upstream" status --porcelain)" ]] || {
        printf 'Existing upstream checkout has changes; leaving it untouched.\n' >&2
        exit 1
    }
else
    mkdir -p -- "$(dirname -- "$upstream")"
    git clone https://github.com/asmyshlyaev177/omarchy-last-session.git "$upstream"
    git -C "$upstream" checkout --detach "$revision"
fi

link "$root/.config/omarchy/last-session.ini" "$HOME/.config/omarchy/last-session.ini"
for unit in desktop-restore.service desktop-autosave.service; do
    link "$root/.config/systemd/user/$unit" "$HOME/.config/systemd/user/$unit"
done
link "$root/.local/bin/scripts" "$HOME/.local/bin/scripts"
systemctl --user daemon-reload
printf 'Installed pinned desktop restore; next Hyprland login activates it.\n'
