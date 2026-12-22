#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 || $EUID == 0 ]]; then
    echo "Usage (as the build user): $0 WORK_DIRECTORY" >&2
    exit 2
fi
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
src="$repo/xwrt/src"
work=$(realpath "$1")
tree="$work/openwrt"
target="$tree/bin/targets/qualcommbe/ipq95xx"
export PATH="$tree/staging_dir/host/bin:$PATH"
export LD_LIBRARY_PATH="$tree/staging_dir/host/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

shopt -s nullglob
nand_images=("$target"/*xiaomi_be10000-squashfs-sysupgrade.bin)
ram_images=("$target"/*xiaomi_be10000-initramfs-uImage.itb)
if [[ ${#nand_images[@]} != 1 || ${#ram_images[@]} != 1 ]]; then
    echo "Expected exactly one BE10000 sysupgrade and one RAM FIT from OpenWrt" >&2
    exit 1
fi

output="$work/output"
mkdir "$output"
umask 077
usign -G -s "$output/build.sec" -p "$output/build.pub" -c 'XWRT local build'
chmod 600 "$output/build.sec"
ucert -I -c "$output/build.ucert" -s "$output/build.sec" -p "$output/build.pub"
native="${nand_images[0]}"
tar -xOf "$native" sysupgrade-xiaomi_be10000/root > "$output/root.squashfs"
image="$output/XWRT_26.12.22_XR10000-local.bin"
python3 "$src/be10000/sign_rootfs.py" "$native" "$output/root.squashfs" "$image" \
    --secret-key "$output/build.sec" --public-key "$output/build.pub" --certificate "$output/build.ucert" \
    --base-sha256 "$(sha256sum "$native" | cut -d' ' -f1)" \
    --release-version 26.12.22_XR10000 --ota-revision 18 --ota-build 3
cp "${ram_images[0]}" "$output/recovery.itb"
python3 "$src/be10000/verify_artifacts.py" "$image" "$output/recovery.itb" \
    --autowan --product --hardware --offload --public-wifi --kernel-version 6.18.68 \
    --release-version 26.12.22_XR10000 --ram-release-version 26.12.22_XR10000
(cd "$output" && sha256sum XWRT_26.12.22_XR10000-local.bin recovery.itb > SHA256SUMS)
