#!/bin/sh
[ "$(cat /tmp/sysinfo/board_name)" = xiaomi,be10000 ] || exit 0
[ ! -f /etc/uci-defaults/10_disable_services ] || exit 0
uci -q get 'firewall.@defaults[0]' >/dev/null || exit 1
uci -q batch <<'UCI'
set firewall.@defaults[0].flow_offloading=1
set firewall.@defaults[0].flow_offloading_hw=1
commit firewall
UCI
