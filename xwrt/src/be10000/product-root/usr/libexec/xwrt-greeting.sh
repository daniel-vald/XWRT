# SPDX-License-Identifier: GPL-2.0-only

if [ -t 1 ] && [ -z "${XIAOMI_MOTD_SHOWN:-}" ]; then
	export XIAOMI_MOTD_SHOWN=1
	if [ -n "${TERM:-}" ] && [ "$TERM" != dumb ]; then
		clear
		printf '\033[3J'
	fi

	xiaomi_release=$( . /etc/openwrt_release; printf '%s' "${DISTRIB_RELEASE:-XWRT}" )
	case "$xiaomi_release" in
		XWRT|XWRT_*) ;;
		*) xiaomi_release="XWRT_$xiaomi_release" ;;
	esac
	xiaomi_shell=ash
	[ -z "${ZSH_VERSION:-}" ] || xiaomi_shell=zsh
	xiaomi_busybox=$( (/bin/ash --help 2>&1 || :) | sed -n '1s/^BusyBox v\([^ ]*\) .*/\1/p' )
	xiaomi_release=${xiaomi_release%_XR10000}
	xiaomi_release=${xiaomi_release%_BE10000}

	printf 'Welcome to Xiaomi Router 10000 (%s)\n\n' "$xiaomi_release"
	printf 'Linux Kernel: %s BusyBox: %s Shell: %s\n\n' "$(uname -r)" "${xiaomi_busybox%.0}" "$xiaomi_shell"
	unset xiaomi_release xiaomi_busybox xiaomi_shell
fi
