#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only

. /lib/functions/caldata.sh

[ "$(board_name)" = 'xiaomi,be10000' ] || exit 0
[ ! -e "/lib/firmware/$FIRMWARE" ] || exit 0

case "$FIRMWARE" in
	ath12k/QCN9274/hw[12].0/cal-pci-0001:01:00.0.bin) offset=0x1000 ;;
	ath12k/QCN9274/hw[12].0/cal-pci-0002:01:00.0.bin) offset=0x33000 ;;
	ath12k/QCN9274/hw[12].0/cal-pci-0003:01:00.0.bin) offset=0x65000 ;;
	*) exit 0 ;;
esac

partition=0:art
[ -n "$(find_mtd_index "$partition")" ] || partition=0:ART
caldata_extract "$partition" "$offset" 0x2d000
