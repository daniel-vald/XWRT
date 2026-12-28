#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_R20_BUILD8_TREE" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
package=package/xwrt-home
home=$package/payload/xwrt-home
grep -qx 'CONFIG_VERSION_NUMBER="26.12.26_XR10000"' .config
grep -qx 'LINUX_VERSION-6.18 = .71' target/linux/generic/kernel-6.18
grep -qx 'PKG_RELEASE:=9' "$package/Makefile"
grep -qx 'LINUX_RELEASE?=1' include/kernel-version.mk
grep -qF '/XWRT_26.12.26_XR10000-R20-build3/' include/feeds.mk
grep -qx 20 "$home/etc/xwrt-ota-revision"
grep -qx 8 "$home/etc/xwrt-ota-build"

install -m 644 "$here"/990[34]-*.patch target/linux/qualcommbe/patches-6.18/
sed -i 's/^LINUX_RELEASE?=1$/LINUX_RELEASE?=2/' include/kernel-version.mk
sed -i 's/-R20-build3\//-R21-build1\//' include/feeds.mk
cp -a "$here/payload/." "$home/"
sed -i 's/^PKG_RELEASE:=9$/PKG_RELEASE:=10/' "$package/Makefile"
sed -i '/^define Package\/ttyd\/conffiles/i define Package/xwrt-home/conffiles\n/etc/config/xwrt-sfp\nendef\n' "$package/Makefile"

luci=feeds/luci/modules/luci-base/src
make -C "$luci" po2lmo
translations=$home/usr/lib/lua/luci/i18n
mkdir -p "$translations"
"$luci/po2lmo" "$here/sfp.ru.po" "$translations/xwrt-sfp.ru.lmo"

feedback=$here/../feedback
sed -e "s/' R20'/' R21'/" -e '/email: from, name: name.value.trim(), subject: currentSubject(),/a\            release: targetRelease,' \
    "$feedback/feedback.js" > "$home/www/luci-static/resources/xwrt/feedback.js"
sed "s/relay({ name, email, subject, message, lang:/relay({ name, email, subject, message, release: 'XWRT 26.12.26 XR10000 R21', lang:/" \
    "$feedback/xwrt-feedback.uc" > "$home/usr/share/ucode/xwrt_feedback.uc"
grep -q 'release: targetRelease' "$home/www/luci-static/resources/xwrt/feedback.js"
grep -q "release: 'XWRT 26.12.26 XR10000 R21'" "$home/usr/share/ucode/xwrt_feedback.uc"

printf '21\n' > "$home/etc/xwrt-ota-revision"
printf '1\n' > "$home/etc/xwrt-ota-build"
bash "$here/stage-package-protection.sh" "$PWD"
