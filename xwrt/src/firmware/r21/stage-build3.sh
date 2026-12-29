#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_R21_BUILD2_TREE" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
package=package/xwrt-home
home=$package/payload/xwrt-home
grep -qx 'PKG_RELEASE:=11' "$package/Makefile"
grep -qx 'LINUX_RELEASE?=2' include/kernel-version.mk
grep -qF '/XWRT_26.12.26_XR10000-R21-build1/' include/feeds.mk
grep -qx 21 "$home/etc/xwrt-ota-revision"
grep -qx 2 "$home/etc/xwrt-ota-build"

git apply "$here/firewall4-package.patch"
install -m 644 "$here/9906-net-sfp-avoid-recursive-phylink-lock.patch" \
    target/linux/qualcommbe/patches-6.18/
install -m 755 "$here/payload/usr/libexec/xwrt-sfp" "$home/usr/libexec/xwrt-sfp"
sed -i 's/^LINUX_RELEASE?=2$/LINUX_RELEASE?=3/' include/kernel-version.mk
sed -i 's/-R21-build1\//-R21-build3\//' include/feeds.mk
sed -i 's/^PKG_RELEASE:=11$/PKG_RELEASE:=12/' "$package/Makefile"
printf '3\n' > "$home/etc/xwrt-ota-build"
