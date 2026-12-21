#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only

if [ ! -f /etc/uci-defaults/10_disable_services ]; then
	uci -q batch <<'EOF'
set system.@system[0].hostname=XWRT
commit system
set luci.main.mediaurlbase=/luci-static/bootstrap
set luci.main.lang=ru
set luci.languages.ru=Русский
commit luci
EOF
	for service in ddns pppoe-server pppoe-relay xl2tpd vsftpd; do
		[ ! -x "/etc/init.d/$service" ] || "/etc/init.d/$service" disable
	done
fi

for section in myddns_ipv4 myddns_ipv6; do
	[ "$(uci -q get "ddns.$section.domain")" = yourhost.example.com ] || continue
	[ "$(uci -q get "ddns.$section.lookup_host")" = yourhost.example.com ] || continue
	uci -q delete "ddns.$section"
done
uci -q commit ddns

exit 0
