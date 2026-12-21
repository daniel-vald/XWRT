if [ -t 1 ] && [ -z "${XIAOMI_MOTD_SHOWN:-}" ]; then
    export XIAOMI_MOTD_SHOWN=1
    if [ -n "${TERM:-}" ] && [ "$TERM" != dumb ]; then
        clear
        printf '\033[3J'
    fi

    xiaomi_release=$(. /etc/openwrt_release; printf '%s' "${DISTRIB_RELEASE:-XWRT}")
    printf 'Welcome to Xiaomi Router BE10000 (%s)\n\n' "$xiaomi_release"
    xiaomi_shell=ash
    [ -z "${ZSH_VERSION:-}" ] || xiaomi_shell=zsh
    xiaomi_busybox=$(/bin/busybox | sed -nE '1s/^(BusyBox v[^ ]*) \(([0-9]{4})-([0-9]{2})-([0-9]{2})[^)]*\).*$/\1 (\4.\3.\2) multi-call bin./p')
    printf '%s (shell: %s)\n\n' "$xiaomi_busybox" "$xiaomi_shell"
    unset xiaomi_release xiaomi_busybox xiaomi_shell
fi
