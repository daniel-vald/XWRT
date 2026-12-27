#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_R19_SOURCE_TREE" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
grep -qx 'CONFIG_VERSION_NUMBER="26.12.26_XR10000"' .config
home=package/xwrt-home/payload/xwrt-home
grep -qx 19 "$home/etc/xwrt-ota-revision"

openwrt=d364805e208b9e126e0b264a9bdc4b4d131609e7
packages=c06882b5a13378bdcc62a09090716f60526c0c90
luci=28ad5ea43adf49915dfa33cd6c1722421c9addfc
git fetch --depth=1 --no-tags https://github.com/openwrt/openwrt.git "$openwrt"
git -C feeds/packages fetch --depth=1 --no-tags https://github.com/openwrt/packages.git "$packages"
git -C feeds/luci fetch --depth=1 --no-tags https://github.com/openwrt/luci.git "$luci"

git restore --source="$openwrt" --worktree -- package/utils/busybox

# Refresh wifi-scripts and carry over the local radio configuration hook.
wifi=package/network/config/wifi-scripts
mac="$wifi/files-ucode/lib/netifd/wireless/mac80211.sh"
python3 "$here/merge_upstream.py" "$PWD" HEAD "$openwrt" "$wifi"
# The Makefile delta from staged R19 is just PKG_RELEASE.
git restore --source="$openwrt" --worktree -- "$wifi/Makefile"
grep -q 'xwrt-radio-txpower' "$mac"

# Python source is separately verified by OpenWrt using the pinned SHA-256.
git -C feeds/packages restore --source="$packages" --worktree -- lang/python/python3 lang/python/python3-version.mk

# Keep XWRT's boot environment layout and import only the host-tool recipe update.
git restore --source="$openwrt" --worktree -- package/boot/uboot-tools/Makefile \
    package/base-files/files/etc/uci-defaults/11_network-migrate-bridges \
    package/base-files/files/lib/functions/network.sh \
    package/base-files/files/lib/functions/uci-defaults.sh

# Merge the LuCI changes on top of the XWRT changes that the release already uses.
python3 "$here/merge_upstream.py" "$PWD/feeds/luci" HEAD "$luci"     modules/luci-base modules/luci-mod-status modules/luci-mod-system modules/luci-mod-network     themes/luci-theme-bootstrap libs/rpcd-mod-luci     applications/luci-app-ddns applications/luci-app-firewall applications/luci-app-package-manager
test ! -e feeds/luci/applications/luci-app-ddns/htdocs/luci-static/resources/view/status/include/70_ddns.js

install -m 644 "$here"/990{0,1,2}-*.patch target/linux/qualcommbe/patches-6.18/
install -m 644 "$here/900-ubihealthd-report-read-errors.patch" package/utils/mtd-utils/patches/
sed -i 's/^PKG_RELEASE:=1$/PKG_RELEASE:=2/' package/utils/mtd-utils/Makefile
sed -i 's/^# CONFIG_ATH12K_THERMAL is not set$/CONFIG_ATH12K_THERMAL=y/' .config
sed -i 's/-R19-build1\//-R20-build3\//' include/feeds.mk
sed -i 's/^PKG_RELEASE:=1$/PKG_RELEASE:=9/' package/xwrt-home/Makefile
printf '20\n' > "$home/etc/xwrt-ota-revision"
printf '8\n' > "$home/etc/xwrt-ota-build"
ota="$here/../../be10000/ota"
install -m 755 "$ota/xwrt-ota" "$home/usr/libexec/xwrt-ota"
install -m 644 "$ota/ota.js" "$home/www/luci-static/resources/xwrt/ota.js"
python3 "$here/stage_feedback.py" "$PWD"

make defconfig
grep -qx 'CONFIG_ATH12K_THERMAL=y' .config
