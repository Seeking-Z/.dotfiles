#!/usr/bin/env bash
set -eu

workdir=$(mktemp -d --tmpdir="${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}" cliphist.XXXXXXXX)
trap 'rm -rf -- "$workdir"' EXIT
cliphist list | rofi -dmenu -no-custom > "$workdir/selection" || exit 0
[[ -s "$workdir/selection" ]] || exit 0

# Decode first so a failed lookup cannot publish a partial clipboard item.
cliphist decode < "$workdir/selection" > "$workdir/payload"
wl-copy < "$workdir/payload"
