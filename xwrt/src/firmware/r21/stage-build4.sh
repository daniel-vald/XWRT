#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_R21_BUILD3_TREE" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
board=$(cd "$here/../../be10000" && pwd)
cd "$1"
package=package/xwrt-home
home=$package/payload/xwrt-home
autowan=package/luci-app-autowan
busybox=package/utils/busybox
fail2ban=package/feeds/packages/fail2ban

grep -qx 'PKG_RELEASE:=12' "$package/Makefile"
grep -qx '  VERSION:=1.0.3-r1' "$package/Makefile"
grep -qx 'PKG_RELEASE:=5' "$autowan/Makefile"
grep -qx 'PKG_RELEASE:=8' "$busybox/Makefile"
grep -qx 'PKG_RELEASE:=1' "$fail2ban/Makefile"
grep -qx 'LINUX_RELEASE?=3' include/kernel-version.mk
grep -qx 21 "$home/etc/xwrt-ota-revision"
grep -qx 3 "$home/etc/xwrt-ota-build"

install -m 755 "$board/autowan/files/usr/libexec/xwrt-autowan" "$autowan/files/usr/libexec/xwrt-autowan"
install -m 644 "$board/product-root/etc/xwrt-luci-rdns.conf" "$home/etc/xwrt-luci-rdns.conf"
install -m 755 "$board/home-security/firewall.fail2ban" "$fail2ban/files/firewall.fail2ban"
install -m 755 "$board/applications/adguardhome.init" "$package/payload/adguardhome/etc/init.d/adguardhome"

sed -i 's/^PKG_RELEASE:=12$/PKG_RELEASE:=13/; s/^  VERSION:=1\.0\.3-r1$/  VERSION:=1.0.3-r2/' "$package/Makefile"
sed -i 's/^PKG_RELEASE:=5$/PKG_RELEASE:=6/' "$autowan/Makefile"
sed -i 's/^PKG_RELEASE:=1$/PKG_RELEASE:=2/' "$fail2ban/Makefile"
sed -i 's/^PKG_RELEASE:=8$/PKG_RELEASE:=9/' "$busybox/Makefile"
sed -i '/^config BUSYBOX_DEFAULT_ARP$/,+2s/^\s*default n$/\tdefault y/' "$busybox/Config-defaults.in"
printf '4\n' > "$home/etc/xwrt-ota-build"
