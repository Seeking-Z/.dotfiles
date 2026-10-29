#!/bin/bash

set -euo pipefail

pkg_dir="$HOME/.dotfiles/packages"
mkdir -p -- "$pkg_dir"
pkg_dir=$(cd -- "$pkg_dir" && pwd -P)

# Both package scripts lock the directory, including when invoked via runuser.
exec 9<"$pkg_dir"
if flock -n -E 75 9; then
    :
else
    status=$?
    if (( status == 75 )); then
        echo "Package list update skipped: installation or update is in progress."
        exit 0
    fi
    echo "Cannot lock package directory: $pkg_dir" >&2
    exit "$status"
fi

stage=$(mktemp -d "$pkg_dir/.update-packages.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

query_packages() {
    local flags=$1 name=$2 status=0
    pacman "$flags" > "$stage/raw" 2> "$stage/errors" 9<&- || status=$?
    # pacman's filtered query returns 1 without output/diagnostics for no matches.
    if [[ -s "$stage/errors" ]] ||
        { (( status != 0 )) && ! { (( status == 1 )) && [[ ! -s "$stage/raw" ]]; }; }; then
        printf 'Package query failed (%s, exit %s); lists unchanged.\n' "$flags" "$status" >&2
        cat -- "$stage/errors" >&2
        return 1
    fi
    if ! LC_ALL=C sort -- "$stage/raw" > "$stage/$name" 9<&-; then
        echo "Package sorting failed ($name); lists unchanged." >&2
        return 1
    fi
    local target="$pkg_dir/$name"
    if [[ -e "$target" || -L "$target" ]]; then
        if [[ ! -f "$target" || -L "$target" ]]; then
            echo "Expected a regular package list: $target" >&2
            return 1
        fi
        chmod --reference="$target" -- "$stage/$name"
    else
        chmod 644 -- "$stage/$name"
    fi
}

echo "Querying explicitly installed packages..."
query_packages -Qqen pacman.txt
query_packages -Qqem aur.txt

published=()
for name in pacman.txt aur.txt; do
    if [[ -f "$pkg_dir/$name" ]]; then
        if cmp -s -- "$stage/$name" "$pkg_dir/$name"; then
            continue
        else
            status=$?
            if (( status != 1 )); then
                echo "Cannot compare $name; already updated: ${published[*]:-none}." >&2
                exit 1
            fi
        fi
    fi
    if ! mv -T -- "$stage/$name" "$pkg_dir/$name" 9<&-; then
        echo "Cannot publish $name; already updated: ${published[*]:-none}. Review the lists before retrying." >&2
        exit 1
    fi
    published+=("$name")
done
echo "Package lists updated. Review the Git diff before keeping these changes."
