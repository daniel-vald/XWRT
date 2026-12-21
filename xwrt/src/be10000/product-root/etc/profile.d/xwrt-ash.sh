if [ -z "${ZSH_VERSION:-}${BASH_VERSION:-}${KSH_VERSION:-}" ] && [ -t 0 ] && [ -t 1 ]; then
    case $- in
        *i*)
            export HISTFILE="$HOME/.ash_history"
            export HISTSIZE=1000
            export HISTFILESIZE=1000
            [ -e "$HISTFILE" ] || (umask 077; : >> "$HISTFILE")

            xwrt_ash_prompt() {
                case "$PWD" in
                    "$HOME"|/root) PS1='Xiaomi > ' ;;
                    *) PS1="Xiaomi ${PWD%/}/ > " ;;
                esac
            }

            cd() {
                command cd "$@" && xwrt_ash_prompt
            }

            xwrt_ash_prompt
            ;;
    esac
fi
