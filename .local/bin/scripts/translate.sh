#!/bin/bash
set -o pipefail

export http_proxy="http://127.0.0.1:10808"
export https_proxy="http://127.0.0.1:10808"

errors=$(mktemp) || exit 1
trap 'rm -f -- "$errors"' EXIT
text=$(LC_ALL=C wl-paste --no-newline --type text 2>"$errors") || {
    status=$?
    if ! grep -Eq '^(Nothing is copied|Clipboard content is not available as )' "$errors"; then
        cat -- "$errors" >&2
        notify-send "Translation" "读取剪贴板失败"
        exit "$status"
    fi
    text=''
}
if [[ -z ${text//[[:space:]]/} ]]; then
    notify-send "Translation" "剪贴板里没有可翻译的文本"
    exit $?
fi

result=$(printf '%s' "$text" | trans -brief -speak :zh) || {
    status=$?
    notify-send "Translation" "翻译失败（退出码 $status）"
    exit "$status"
}
if [[ -z ${result//[[:space:]]/} ]]; then
    notify-send "Translation" "翻译服务没有返回译文"
    exit 1
fi

notify-send -- "Translation" "$result"
