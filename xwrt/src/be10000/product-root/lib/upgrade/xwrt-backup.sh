# SPDX-License-Identifier: GPL-2.0-only

xwrt_filter_upgrade_files() {
	local file="$1"
	# Preserve configuration and user data while updating packaged hooks and binaries.
	sed -i \
		-e '\,^/etc/xwrt-build-id$,d' \
		-e '\,^/etc/xwrt-ota-revision$,d' \
		-e '\,^/etc/xwrt-ota-build$,d' \
		-e '\,^/etc/xwrt-ota-channel$,d' \
		-e '\,^/etc/openclash/core/,d' \
		-e '\,^/etc/rc\.d/,d' \
		-e '\,^/etc/init\.d/ttyd$,d' \
		-e '\,^/etc/profile\.d/xwrt-\(ash\|ttyd\)\.sh$,d' \
		-e '\,^/etc/nginx/conf\.d/\(luci\.locations\|xwrt-ttyd\..*\)$,d' \
		-e '\,^/usr/libexec/dv-ttyd-\(session\|webui\)$,d' \
		"$file"
}
