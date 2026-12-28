#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_R21_BUILD1_TREE" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
package=package/xwrt-home
home=$package/payload/xwrt-home
grep -qx 'PKG_RELEASE:=10' "$package/Makefile"
grep -qx 21 "$home/etc/xwrt-ota-revision"
grep -qx 1 "$home/etc/xwrt-ota-build"

# Preserve the staged hostapd recipes and apply the one selected upstream fix.
hostapd_fix=7e735c4836928315b15f0d1fa0899668a65590bd
git fetch --depth=2 --no-tags https://github.com/openwrt/openwrt.git "$hostapd_fix"
git diff "$hostapd_fix^" "$hostapd_fix" -- package/network/services/hostapd | git apply
grep -qx 'PKG_RELEASE:=6' package/network/services/hostapd/Makefile

git apply "$here/rootfs-package-lock.patch"
install -m 755 "$here/lock_firmware_packages.py" scripts/xwrt-lock-firmware-packages
sed -i 's/^PKG_RELEASE:=10$/PKG_RELEASE:=11/' "$package/Makefile"
printf '2\n' > "$home/etc/xwrt-ota-build"
