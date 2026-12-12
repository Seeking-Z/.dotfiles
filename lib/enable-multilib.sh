#!/usr/bin/env bash
# Called as root only after the installer has obtained confirmation.
set -euo pipefail

enable_multilib() (
    local config=$1 repos work backup servers
    if [[ ! -f $config || -L $config ]]; then
        echo "Expected a regular pacman configuration file: $config" >&2
        exit 1
    fi
    exec 8<"$config"
    flock -n 8
    repos=$(pacman-conf --config "$config" --repo-list)
    grep -Fxq multilib <<< "$repos" && exit 0

    work=$(mktemp -d -- "${config%/*}/.multilib.XXXXXXXX")
    trap 'rm -rf -- "$work"' EXIT
    cp -a -- "$config" "$work/original"
    cp -a -- "$work/original" "$work/new"
    # Uncomment only the stock pair. Leave multilib-testing and custom mirrors alone.
    awk '
        /^[[:space:]]*#[[:space:]]*\[multilib\][[:space:]]*$/ {
            if (++found > 1) exit 1
            sub(/#/, "")
            print
            if (getline <= 0) exit 1
            if ($0 !~ /^[[:space:]]*#[[:space:]]*Include[[:space:]]*=[[:space:]]*\/etc\/pacman[.]d\/mirrorlist[[:space:]]*$/) exit 1
            sub(/#/, "")
        }
        { print }
        END {
            if (!found) print "\n[multilib]\nInclude = /etc/pacman.d/mirrorlist"
        }
    ' "$work/original" > "$work/new" || {
        echo "Unrecognized [multilib] block. Enable it manually in $config." >&2
        exit 1
    }
    servers=$(pacman-conf --config "$work/new" -r multilib Server)
    if [[ -z $servers ]] || ! cmp -s -- "$work/original" "$config"; then
        echo "Invalid candidate or concurrent change to $config. No replacement made." >&2
        exit 1
    fi
    backup="$config.bak.${work##*.}"
    ln -T -- "$work/original" "$backup"
    printf 'Backup: %s\n' "$backup"
    mv -T -- "$work/new" "$config"
    echo "Enabled [multilib] in $config."
)

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    enable_multilib /etc/pacman.conf
fi
