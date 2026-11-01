#!/usr/bin/env bash
# Apply only the reviewed patch, or accept that exact patch on a repeat install.
apply_desktop_session_patch() {
    local checkout="$1" patch="$2" current expected
    if ! git -C "$checkout" diff --cached --quiet ||
        [[ -n "$(git -C "$checkout" ls-files --others --exclude-standard)" ]]; then
        printf 'Upstream has staged or untracked changes; leaving it untouched.\n' >&2
        return 1
    fi
    current=$(git -C "$checkout" diff --no-ext-diff --no-textconv --no-color --binary --full-index HEAD) || return
    expected=$(cat -- "$patch") || return
    if [[ -z "$expected" ]]; then
        printf 'Desktop session compatibility patch is empty.\n' >&2
        return 1
    fi
    if [[ "$current" == "$expected" ]]; then
        return 0
    fi
    if [[ -n "$current" ]]; then
        printf 'Upstream changes differ from the managed patch; leaving them untouched.\n' >&2
        return 1
    fi
    git -C "$checkout" apply --check -- "$patch" || return
    git -C "$checkout" apply -- "$patch" || return
    current=$(git -C "$checkout" diff --no-ext-diff --no-textconv --no-color --binary --full-index HEAD) || return
    if [[ "$current" != "$expected" ]]; then
        printf 'Applied desktop session patch differs from expected content.\n' >&2
        return 1
    fi
}
