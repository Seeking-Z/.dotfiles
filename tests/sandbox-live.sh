#!/usr/bin/env bash
# Explicit live test. Only files in a newly allocated exchange subdirectory are removed.
set -euo pipefail
sandbox=$HOME/.local/bin/scripts/sandbox
"$sandbox" --check --share
src=$(mktemp -d "$HOME/Sandbox/input/test.XXXXXXXX")
dst=$(mktemp -d "$HOME/Sandbox/output/test.XXXXXXXX")
trap 'rm -rf -- "$src" "$dst"' EXIT
echo old > "$dst/old"
name="test-$$"
"$sandbox" --name "$name" --share -- bash -ec '
    test "$(cat "$2/old")" = old
    rm "$2/old"
    touch "$2/ready"
    for i in {1..100}; do
        if test -f "$1/new"; then
            ! touch "$1/forbidden" 2>/dev/null
            cp "$1/new" "$2/result"
            exit
        fi
        sleep .1
    done
    exit 1
' bash "$src" "$dst" &
child=$!
for i in {1..100}; do [[ -e $dst/ready ]] && break; sleep .1; done
test -f "$dst/ready"
"$sandbox" --list | grep "^$name[[:space:]]"
if "$sandbox" --name "$name" -- true; then exit 1; fi
echo current > "$src/new"
wait "$child"
test ! -e "$src/forbidden"
test ! -e "$dst/old"
cmp "$src/new" "$dst/result"
"$sandbox" -- bash -ec 'test ! -e "$HOME/Sandbox" && test ! -e "$HOME/.dotfiles/.git"'
if "$sandbox" --list | grep "^$name[[:space:]]"; then exit 1; fi
echo "PASS 实时交换、并发重名和退出回收"
"$sandbox" --name "$name" -- sleep 120 &
child=$!
for i in {1..80}; do
    "$sandbox" --list | grep -q "^$name[[:space:]]" && break
    sleep .1
done
sleep 1
kill -KILL "$child"
wait "$child" 2>/dev/null || true
for i in {1..100}; do
    [[ -d $XDG_RUNTIME_DIR/dotfiles-sandbox/instance-$name ]] || break
    sleep .1
done
test ! -d "$XDG_RUNTIME_DIR/dotfiles-sandbox/instance-$name"
echo "PASS 启动器异常退出回收"
