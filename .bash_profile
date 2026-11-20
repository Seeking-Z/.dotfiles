#
# ~/.bash_profile
#

[[ -f ~/.bashrc ]] && . ~/.bashrc

case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$PATH:$HOME/.local/bin" ;;
esac
