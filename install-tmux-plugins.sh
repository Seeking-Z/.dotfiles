#!/usr/bin/env bash
set -euo pipefail

plugins="$HOME/.tmux/plugins"
[[ -r "$HOME/.tmux.conf" ]] || { echo 'Deploy ~/.tmux.conf before installing plugins.' >&2; exit 1; }
mkdir -p -- "$plugins"
exec 9<"$plugins"
flock 9

# Stage fresh clones on the destination filesystem. Failed downloads are retried
# on the next deployment without altering previously installed plugins.
stage=$(mktemp -d "$plugins/.install-XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
if [[ ! -e "$plugins/tpm" && ! -L "$plugins/tpm" ]]; then
    GIT_TERMINAL_PROMPT=0 git clone https://github.com/tmux-plugins/tpm "$stage/tpm"
    mv -T -- "$stage/tpm" "$plugins/tpm"
fi
mkdir "$stage/plugins"
for existing in "$plugins"/*; do
    [[ -e "$existing" || -L "$existing" ]] || continue
    ln -s -- "$existing" "$stage/plugins/"
done

# TPM reads its plugin path from a running server. Isolate its commands from
# the user's sessions, and keep the temporary server free of login plugins.
export TMUX_TMPDIR
TMUX_TMPDIR=$(mktemp -d)
unset TMUX TMUX_PANE
cleanup() {
    tmux kill-server 2>/dev/null || :
    rm -rf -- "$TMUX_TMPDIR" "$stage"
}
trap cleanup EXIT
tmux -f /dev/null start-server \; set-option -s exit-empty off \; set-environment -g TMUX_PLUGIN_MANAGER_PATH "$stage/plugins/" 9<&-
"$plugins/tpm/bin/install_plugins"
for clone in "$stage/plugins"/*; do
    [[ -L "$clone" ]] || mv -T -- "$clone" "$plugins/${clone##*/}"
done
