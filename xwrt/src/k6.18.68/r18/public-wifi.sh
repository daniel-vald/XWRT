#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only

set -eu
[ "$(cat /tmp/sysinfo/board_name)" = xiaomi,be10000 ] || exit 0
# The restore archive remains available until the OpenWrt done service.
for restored in /sysupgrade.tgz /tmp/sysupgrade.tar /.xwrt-extroot-upgrade.tgz /overlay/.xwrt-build-id; do
	[ ! -e "$restored" ] || exit 0
done

[ "$(uci -q get wireless.radio0.band)" = 5g ] || exit 1
[ "$(uci -q get wireless.radio2.band)" = 2g ] || exit 1

for ap in default_radio0 default_radio2; do
	[ "$(uci -q get "wireless.$ap.ssid")" = XWRT ] || exit 0
	[ "$(uci -q get "wireless.$ap.encryption")" = none ] || exit 0
	[ "$(uci -q get "wireless.$ap.disabled")" = 1 ] || exit 0
done

key=XWRT1234
if [ -e /proc/device-tree/chosen/xwrt,ram-test ]; then
	key=$(hexdump -v -n 16 -e '1/1 "%02x"' /dev/random)
	[ "${#key}" = 32 ] || exit 1
fi
umask 077
uci -q batch <<EOF
set wireless.radio0.country=US
set wireless.radio0.channel=36
set wireless.radio0.htmode=EHT160
set wireless.radio0.disabled=0
set wireless.radio2.country=US
set wireless.radio2.channel=1
set wireless.radio2.htmode=EHT40
set wireless.radio2.disabled=0
set wireless.default_radio0.ssid='XWRT 5.2 GHz'
set wireless.default_radio2.ssid='XWRT 2.4 GHz'
set wireless.default_radio0.encryption=sae-mixed
set wireless.default_radio2.encryption=sae-mixed
set wireless.default_radio0.key='$key'
set wireless.default_radio2.key='$key'
set wireless.default_radio0.disabled=0
set wireless.default_radio2.disabled=0
commit wireless
EOF
chmod 0600 /etc/config/wireless
