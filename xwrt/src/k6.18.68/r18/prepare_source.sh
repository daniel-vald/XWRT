#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 || $EUID == 0 ]]; then
    echo "Usage (as an unprivileged user): $0 NEW_WORK_DIRECTORY" >&2
    exit 2
fi
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
src="$repo/xwrt/src"
release="$repo/xwrt/sources/xr10000-26.12.22"
build_dir=$(realpath -m "$1")
mkdir "$build_dir"
inputs="$build_dir/inputs"
mkdir "$inputs" "$build_dir/downloads" "$build_dir/feeds"

release_url=https://github.com/daniel-vald/XWRT/releases/download/XWRT_26.12.22_XR10000-R18
archive=XWRT_26.12.22_XR10000-R18-build-inputs.zip
curl -fL --retry 5 --retry-all-errors "$release_url/$archive" -o "$build_dir/downloads/$archive"
(cd "$build_dir/downloads" && grep -F "  $archive" "$release/BUILD_INPUTS.SHA256" | sha256sum -c -)
unzip -oq "$build_dir/downloads/$archive" -d "$inputs"
(cd "$inputs" && sha256sum -c build-inputs.SHA256SUMS)
archive=XWRT_26.12.22_XR10000-R18-build3-inputs.zip
curl -fL --retry 5 --retry-all-errors "$release_url/$archive" -o "$build_dir/downloads/$archive"
(cd "$build_dir/downloads" && grep -F "  $archive" "$repo/xwrt/releases/XWRT_26.12.22_XR10000/SHA256SUMS" | sha256sum -c -)
mkdir "$inputs/build3"
unzip -oq "$build_dir/downloads/$archive" -d "$inputs/build3"
(cd "$inputs/build3" && sha256sum -c SHA256SUMS)
stock=miwifi_rc01_firmware_d6c13_1.1.16.bin
curl -fL --retry 5 --retry-all-errors "https://cdn.cnbj1.fds.api.mi-img.com/xiaoqiang/rom/rc01/$stock" -o "$inputs/$stock"
(cd "$inputs" && grep -F "  $stock" "$release/SHA256SUMS" | sha256sum -c -)

tree="$build_dir/openwrt"
base=2e42fc0fd297ffd7290d438edd038efcb2a629d6
git -C "$repo" worktree add --detach "$tree" "$base"
git -C "$tree" rev-parse HEAD > "$tree/.xwrt-openwrt-revision"

fetch_feed() {
    local name=$1 revision=$2 directory="$build_dir/feeds/$1"
    git init -q "$directory"
    git -C "$directory" remote add origin "https://github.com/openwrt/$name.git"
    git -C "$directory" fetch --depth=1 origin "$revision"
    git -C "$directory" checkout --detach FETCH_HEAD
    test "$(git -C "$directory" rev-parse HEAD)" = "$revision"
    git -C "$directory" rev-parse HEAD > "$directory/.xwrt-revision"
}
fetch_feed packages 5da34d372f07ac6e179cbc9326764be057f2091c
fetch_feed luci fde109ce2468b20797ed672bfbc08a52a95dfd29

luci_tools="$build_dir/feeds/luci/modules/luci-base/src"
make -C "$luci_tools" po2lmo
translation="$src/home-luci"
mkdir -p "$translation/root/usr/lib/lua/luci/i18n"
"$luci_tools/po2lmo" "$translation/openclash.ru.po" "$translation/root/usr/lib/lua/luci/i18n/openclash.ru.lmo"

python3 "$src/be10000/board.py" "$tree" "$repo/xwrt/sources/be10000" "$inputs/board-xiaomi_be10000.qcn9274"
python3 "$src/be10000/stage_offload.py" "$tree" "$repo/xwrt/sources/be10000" "$inputs/qcn9274-regdb.bin"
python3 "$src/be10000/stage_home.py" "$tree" "$inputs"

cd "$tree"
printf 'src-link packages %s\nsrc-link luci %s\n' "$build_dir/feeds/packages" "$build_dir/feeds/luci" > feeds.conf
./scripts/feeds update packages luci
python3 "$src/be10000/stage_web.py" "$tree"
./scripts/feeds install -a
for recipe in package/feeds/packages/adguardhome package/feeds/packages/ttyd \
    package/feeds/luci/luci-app-adguardhome; do
    if [[ -L $recipe ]]; then unlink "$recipe"; fi
done

kernel="$src/k6.18.68"
git apply "$kernel/kernel-6.18.patch"
git apply --exclude='target/linux/generic/kernel-6.18' \
    --exclude='target/linux/generic/hack-6.18/904-debloat_dma_buf.patch' \
    --include='target/linux/generic/*' "$inputs/openwrt-0e2b0b68295c.patch"
git apply --whitespace=nowarn "$kernel/ppe-conntrack.patch"
cp "$release/base/BUILD.config" .config
python3 "$kernel/r10/stage.py" "$tree" --from-source
python3 "$kernel/r18/stage.py" "$tree"

# Build 3 uses these later OpenWrt package recipes and the pinned zsh commit.
git -C "$repo" diff --binary "$base" refs/tags/XWRT_26.12.22_XR10000-R18-build3 -- \
    package/system/ca-certificates package/libs/elfutils package/libs/openssl \
    package/libs/pcre2 package/libs/ustream-ssl | git apply
packages="$build_dir/feeds/packages"
git -C "$packages" fetch --depth=1 origin fe82ce45ca541943399ed4b622770adfb771880d
git -C "$packages" checkout FETCH_HEAD -- utils/zsh
python3 "$src/be10000/stock_bdf.py" "$inputs/board-xiaomi_be10000.qcn9274" \
    "$inputs/$stock" package/firmware/ipq-wifi/files/board-xiaomi_be10000.qcn9274
sed -i 's/^CONFIG_VERSION_NUMBER=.*/CONFIG_VERSION_NUMBER="26.12.22_XR10000"/' .config
python3 "$kernel/r18/stage_source.py" "$tree" "$inputs"
for option in CONFIG_PACKAGE_6in4 CONFIG_PACKAGE_fail2ban CONFIG_PACKAGE_luci-app-xwrt-nfc; do
    sed -i -e "/^$option=/d" -e "/^# $option is not set$/d" .config
    printf '%s=y\n' "$option" >> .config
done
make defconfig
