#!/bin/bash

export http_proxy="http://127.0.0.1:10808"
export https_proxy="http://127.0.0.1:10808"

if ! text=$(wl-paste); then
    printf 'Could not read clipboard; translation cancelled.\n' >&2
    exit 1
fi

exec kitty --hold --class translate-popup bash -o pipefail -c '
    printf "%s" "$1" | trans
    status=$?
    if (( status != 0 )); then
        printf "Translation failed (exit %s).\n" "$status" >&2
    fi
    exit "$status"
' translate-detail "$text"
