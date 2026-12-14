# Oh My Zsh sources this file before .zshrc selects the vi keymaps.
(( $+commands[fzf] )) || return 0

_dotfiles_require() {
    local tool
    for tool in "$@"; do
        if (( ! $+commands[$tool] )); then
            print -u2 -- "Missing command: $tool"
            return 127
        fi
    done
}

_fzf_compgen_path() {
    _dotfiles_require fd && command fd --hidden --no-ignore --color=never -- . "$1"
}

_fzf_compgen_dir() {
    _dotfiles_require fd && command fd --hidden --no-ignore --color=never --type d -- . "$1"
}

_dotfiles_init_fzf() {
    # fzf tests the preview width (55% of the terminal) for its alternate layout.
    typeset -g _dotfiles_fzf_helper="zsh -f ${(q)ZSH_CUSTOM}/fzf-helper"
    typeset -g _dotfiles_fzf_ui="--style=full --layout=reverse --height=80% \
--preview-window='right,55%,<55(down,50%)' \
--bind=ctrl-p:up,ctrl-n:down,ctrl-/:toggle-preview,shift-up:preview-up,shift-down:preview-down"
    local preview="$_dotfiles_fzf_helper preview {}"
    local paths="$_dotfiles_fzf_ui --preview=${(qqq)preview}"
    typeset -g FZF_CTRL_R_OPTS="$_dotfiles_fzf_ui"
    typeset -g FZF_CTRL_T_OPTS="$paths" FZF_ALT_C_OPTS="$paths"
    typeset -g FZF_COMPLETION_PATH_OPTS="$paths" FZF_COMPLETION_DIR_OPTS="$paths"
    if (( $+commands[fd] )); then
        export FZF_DEFAULT_COMMAND='fd --hidden --no-ignore --color=never --type f --type l'
        typeset -g FZF_CTRL_T_COMMAND='fd --hidden --no-ignore --color=never --strip-cwd-prefix=never'
        typeset -g FZF_ALT_C_COMMAND="$FZF_CTRL_T_COMMAND --type d"
    else
        typeset -g FZF_CTRL_T_COMMAND='' FZF_ALT_C_COMMAND=''
    fi

    if [[ -o zle && -t 0 ]]; then
        source <(command fzf --zsh)
        bindkey -M vicmd '^R' redo
    fi
}

ff() {
    _dotfiles_require fd nvim || return
    local selected
    selected=$(command fd --hidden --no-ignore --type f --type l --print0 |
        FZF_DEFAULT_OPTS="$FZF_CTRL_T_OPTS" command fzf --read0 --scheme=path --query="$*") || return
    command nvim -- "$selected"
}

fcd() {
    _dotfiles_require fd || return
    local selected
    selected=$(command fd --hidden --no-ignore --type d --print0 |
        FZF_DEFAULT_OPTS="$FZF_ALT_C_OPTS" command fzf --read0 --scheme=path --query="$*") || return
    builtin cd -- "$selected"
}

ft() {
    _dotfiles_require rg nvim || return
    # Keep path and line number separate even when a filename contains colons.
    local search="$_dotfiles_fzf_helper search {q}" selected filename line
    selected=$(FZF_DEFAULT_OPTS="$_dotfiles_fzf_ui" command fzf --disabled --query="$*" \
        --bind="start:reload:$search" --bind="change:reload:sleep 0.1; $search" \
        --delimiter=$'\t' --preview="$_dotfiles_fzf_helper preview {1} {2}" < /dev/null) || return
    IFS=$'\t' read -r filename line _ <<< "$selected"
    [[ $line == <-> ]] || return 1
    command nvim "+$line" -- "$filename"
}
