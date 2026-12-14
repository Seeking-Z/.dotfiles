# Only replace interactive aliases when the corresponding tool is available.
if (( $+commands[eza] )); then
    alias ls='eza --icons=auto --group-directories-first'
    alias l='ls --long --all'
    alias ll='ls --long --header --git'
    alias la='ll --all'
    alias lmt='la --sort=modified --reverse'
    alias lt='ls --tree --level=2 --all'
fi

if (( $+commands[bat] )); then
    alias b='bat --style=plain --paging=never'
fi
