#!/bin/sh

. /lib/functions/uci-defaults.sh

[ "$(board_name)" = xiaomi,be10000 ] || exit 0
board_config_update
ucidef_set_led_default system "System" "white:status" 1
ucidef_set_led_netdev wan "Internet" "white:network" wan "link"
ucidef_set_led_netdev eth1 "Eth1" "90000.mdio-1:01:green:lan-1" wan "link tx rx"
ucidef_set_led_netdev eth2 "Eth2" "90000.mdio-1:02:green:lan-2" lan2 "link tx rx"
ucidef_set_led_netdev eth3 "Eth3" "90000.mdio-1:03:green:lan-3" lan3 "link tx rx"
ucidef_set_led_netdev eth4 "Eth4" "90000.mdio-1:04:green:lan-4" lan4 "link tx rx"
ucidef_set_led_netdev sfp "SFP+" "green:sfp" sfp "link tx rx"
board_config_flush
