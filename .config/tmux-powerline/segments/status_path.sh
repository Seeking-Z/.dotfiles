# shellcheck shell=bash
# Keep room for the active window without another tmux query per refresh.
run_segment() {
	local info width dir limit
	info=$(tmux display-message -p '#{client_width} #{pane_current_path}') || return 1
	width=${info%% *}
	dir=${info#* }
	if [[ $dir == "$HOME" || $dir == "$HOME/"* ]]; then
		dir="~${dir#"$HOME"}"
	fi

	limit=${TMUX_POWERLINE_SEG_PWD_MAX_LEN:-40}
	if (( width < 90 )); then
		[[ $dir == / ]] || dir=${dir##*/}
		limit=14
	fi
	if (( ${#dir} > limit )); then
		dir="…${dir:1-limit}"
	fi
	# Paths are literal text, including any tmux format characters.
	printf '%s' "${dir//#/##}"
}
