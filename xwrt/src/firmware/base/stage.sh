#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_R18_SOURCE_TREE" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
upstream=b1a5dd519a2a62de7b2103972f7fe102ef279925
grep -qx 'CONFIG_VERSION_NUMBER="26.12.22_XR10000"' .config
grep -qx 'LINUX_VERSION-6.18 = .68' target/linux/generic/kernel-6.18
git fetch --depth=1 --no-tags https://github.com/openwrt/openwrt.git "$upstream"

# These recipe trees have no XWRT overlay. Replace them with their pinned upstream state.
for package in package/libs/elfutils package/kernel/nat46 \
    package/network/services/{dnsmasq,dropbear,odhcpd} package/network/utils/{iw,iwinfo} \
    package/system/{mtd,procd} package/utils/ucode; do
    git restore --source="$upstream" --worktree -- "$package"
done

# Preserve XWRT firewall4 patches and rebuild both TLS consumers against the R18 fix.
for package in package/network/config/{firewall4,netifd}; do
    git show "$upstream:$package/Makefile" |
        sed 's/^PKG_RELEASE:=1$/PKG_RELEASE:=2/' > "$package/Makefile"
done
netifd_utils=package/network/config/netifd/files/lib/netifd/utils.uc
git show "$upstream:$netifd_utils" > "$netifd_utils"
# firewall4 59a9db83 already matches a wlan device type inside a multiline uevent.
sed -i '/^@@ -443,1 +443,1 @@$/,+2d' package/network/config/firewall4/patches/900-xwrt-reconcile-wifi.patch
grep -qx 'PKG_SOURCE_VERSION:=56be6cb483d6dc241a46a01b477e45af062123dd' package/libs/ustream-ssl/Makefile
git show "$upstream:package/libs/uclient/Makefile" |
    sed 's/^PKG_RELEASE=2$/PKG_RELEASE=3/' > package/libs/uclient/Makefile
sed -i 's/^PKG_RELEASE:=1$/PKG_RELEASE:=2/' package/libs/ustream-ssl/Makefile

generic=target/linux/generic
git restore --source="$upstream" --worktree -- \
    "$generic/backport-6.18/707-v7.5-netfilter-flowtable-do-not-clear-the-offload-bit-twi.patch" \
    "$generic/hack-6.18/650-netfilter-add-xt_FLOWOFFLOAD-target.patch" \
    "$generic/pending-6.18/700-netfilter-nft_flow_offload-handle-netdevice-events-f.patch" \
    "$generic/pending-6.18/708-netfilter-flowtable-tear-down-direct-xmit-flows-when.patch"
# These two xHCI backports are already present in Linux 6.18.69 and later.
rm -f -- "$generic/backport-6.18/856-02-v7.3-xhci-prevent-endpoint-recovery-after-roothub-disconnect.patch" \
    "$generic/backport-6.18/856-03-v7.3-xhci-avoid-xhc-endpoint-changes-after-disconnect-or-link-error.patch"
# OpenWrt 8cca45932e. Keep the XWRT PPE and phylink dependencies.
sed -i \
    -e 's/$(call AutoProbe,qcom-ppe)/$(call AutoProbe,qcom-ppe,1)/' \
    -e 's/$(call AutoProbe,pcs-qcom-ipq9574)/$(call AutoProbe,pcs-qcom-ipq9574,1)/' \
    package/kernel/linux/modules/netdevices.mk
cat > target/linux/generic/kernel-6.18 <<'EOF'
LINUX_VERSION-6.18 = .71
LINUX_KERNEL_HASH-6.18.71 = d11c81147c62c5e79497a5b21c53e157cc76ffca768b677f52d8433664896536
EOF

sed -i 's/^CONFIG_VERSION_NUMBER=.*/CONFIG_VERSION_NUMBER="26.12.26_XR10000"/' .config
for selection in rom feed; do
    mode=m
    [[ $selection != rom ]] || mode=y
    while IFS= read -r package; do
        sed -i -e "/^CONFIG_PACKAGE_${package}=/d" \
            -e "/^# CONFIG_PACKAGE_${package} is not set$/d" .config
        printf 'CONFIG_PACKAGE_%s=%s\n' "$package" "$mode" >> .config
    done < "$here/$selection-packages"
done

home=package/xwrt-home/payload/xwrt-home
printf '19\n' > "$home/etc/xwrt-ota-revision"
printf '1\n' > "$home/etc/xwrt-ota-build"
install -m 755 "$here/xwrt-usb-status" "$home/usr/sbin/xwrt-usb-status"
install -m 755 "$here/xwrt-kmods" "$home/usr/sbin/xwrt-kmods"
install -m 644 "$here/keep-kmods" "$home/lib/upgrade/keep.d/xwrt-kmods"
cat >> include/feeds.mk <<'EOF'

define XwrtKmodRepository
https://daniel-vald.github.io/XWRT/targets/qualcommbe/ipq95xx/kmods/XWRT_26.12.26_XR10000-R19-build1/$(LINUX_VERSION)-$(LINUX_RELEASE)-$(LINUX_VERMAGIC)/packages.adb
endef
EOF
sed -i '/call FeedSourcesAppendAPK.*distfeeds.list/a\	echo "$(XwrtKmodRepository)" >> $(1)/etc/apk/repositories.d/distfeeds.list' package/base-files/Makefile
sed -i '/^xwrt_filter_upgrade_files() {/a\	test ! -x /usr/sbin/xwrt-kmods || /usr/sbin/xwrt-kmods save || return 1' \
    "$home/lib/upgrade/xwrt-backup.sh"
sed -i '/^\s*local file="\$1"/a\	[ ! -s /etc/xwrt-kmods.list ] || grep -qxF /etc/xwrt-kmods.list "$file" || printf "%s\\n" /etc/xwrt-kmods.list >> "$file"' \
    "$home/lib/upgrade/xwrt-backup.sh"

bash "$here/stage-feeds.sh" "$PWD"
bash "$here/stage-mihomo.sh" "$PWD"
make defconfig
while IFS= read -r package; do
    grep -qx "CONFIG_PACKAGE_${package}=y" .config
done < "$here/rom-packages"
while IFS= read -r package; do
    grep -qx "CONFIG_PACKAGE_${package}=m" .config
done < "$here/feed-packages"
