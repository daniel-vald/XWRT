if [ "${XWRT_TTYD_LOGIN:-}" = 1 ]; then
    unset XWRT_TTYD_LOGIN
    case $- in
        *i*)
            if [ "$(id -u)" = 0 ] && [ -t 0 ] && [ -t 1 ] && [ -x /usr/bin/zsh ]; then
                exec /usr/bin/zsh -l
            fi
            ;;
    esac
fi
