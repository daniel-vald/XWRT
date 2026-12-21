be10000_find_raw_mtd_index() {
	local name="$1" device
	for device in /sys/class/mtd/mtd[0-9]*; do
		[ -r "$device/name" ] && [ -r "$device/type" ] || continue
		[ "$(cat "$device/name")" = "$name" ] || continue
		[ "$(cat "$device/type")" = nand ] || continue
		printf '%s\n' "${device##*/mtd}"
		return 0
	done
	return 1
}

be10000_check_image() {
	local image="$1"
	local board=sysupgrade-xiaomi_be10000
	local sections

	sections="$(tar tf "$image")" || return 1
	[ "$(printf '%s\n' "$sections" | sort)" = "$(printf '%s\n' "$board/" \
		"$board/CONTROL" "$board/kernel" "$board/root")" ] || return 1
	[ "$(tar xOf "$image" "$board/CONTROL")" = 'BOARD=xiaomi_be10000' ] || return 1
	[ "$(tar xOf "$image" "$board/kernel" | hexdump -v -n 4 -e '1/1 "%02x"')" = d00dfeed ] || return 1
	[ "$(tar xOf "$image" "$board/root" | hexdump -v -n 4 -e '1/1 "%02x"')" = 68737173 ] || return 1

	nand_do_platform_check xiaomi,be10000 "$image"
}
