# Bash helpers for install.sh. Sourcing this file performs no deployment.

backup() {
    local target="$1"
    local saved="$target.bak"

    if [[ ! -e "$target" || -L "$target" ]]; then
        return 0
    fi
    if [[ ! -f "$target" && ! -d "$target" ]]; then
        printf 'Unsupported target type: %s\n' "$target" >&2
        return 1
    fi
    if [[ -e "$saved" || -L "$saved" ]]; then
        printf 'Backup already exists: %s; resolve it before replacing %s\n' "$saved" "$target" >&2
        return 1
    fi

    # -T prevents directory nesting; -n also protects a backup created after
    # the existence check. GNU mv -n may return success without moving anything.
    if ! mv -T -n -- "$target" "$saved"; then
        printf 'Backup failed: %s -> %s\n' "$target" "$saved" >&2
        return 1
    fi
    if [[ -e "$target" || -L "$target" ]]; then
        printf 'Backup not moved; refusing to replace: %s\n' "$target" >&2
        return 1
    fi
    printf 'Backup: %s -> %s\n' "$target" "$saved"
}

link() {
    local source="$1"
    local target="$2"

    if [[ ! -e "$source" ]]; then
        printf 'Source not found: %s\n' "$source" >&2
        return 1
    fi
    if [[ -L "$target" ]]; then
        if [[ "$(readlink -- "$target")" == "$source" ]]; then
            printf 'Already linked: %s\n' "$target"
            return 0
        fi
        ln -sfT -- "$source" "$target" || return 1
        printf 'Relinked: %s -> %s\n' "$target" "$source"
        return 0
    fi

    backup "$target" || return 1
    mkdir -p -- "$(dirname -- "$target")" || return 1
    if ! ln -sT -- "$source" "$target"; then
        printf 'Link failed: %s; any original backup remains at %s.bak\n' "$target" "$target" >&2
        return 1
    fi
    printf 'Linked: %s -> %s\n' "$target" "$source"
}
