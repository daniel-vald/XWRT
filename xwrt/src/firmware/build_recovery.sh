#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 3 ]]; then
    echo "Usage: $0 BUILT_OPENWRT_TREE RECOVERY_ROOT NEW_RECOVERY_FIT" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
tree=$(realpath "$1")
recovery=$(realpath -m "$2")
output=$(realpath -m "$3")
test ! -e "$output"
shopt -s nullglob
roots=("$tree"/build_dir/target-*/root-qualcommbe)
(( ${#roots[@]} == 1 ))
firmware_lock=()
if [[ -x "$tree/scripts/xwrt-lock-firmware-packages" ]]; then
    firmware_lock=(--firmware-lock "$tree/scripts/xwrt-lock-firmware-packages")
fi
python3 "$here/prepare_recovery.py" "${roots[0]}" "$recovery" --apk "$tree/staging_dir/host/bin/apk" "${firmware_lock[@]}"

# Produce the standard OpenWrt RAM FIT with a separate rootfs.
make -C "$tree" -j"${JOBS:-$(nproc)}" V=s target/linux/install CONFIG_TARGET_ROOTFS_SQUASHFS= TARGET_DIR="$recovery"
images=("$tree"/build_dir/target-*/linux-qualcommbe_ipq95xx/Image-initramfs)
(( ${#images[@]} == 1 ))
size=$(stat -c %s "${images[0]}")
if (( size > 67108864 )); then
    printf 'RAM Image length %d exceeds 67108864 bytes\n' "$size" >&2
    exit 1
fi
fits=("$tree"/bin/targets/qualcommbe/ipq95xx/*-xiaomi_be10000-initramfs-uImage.itb)
(( ${#fits[@]} == 1 ))
cp -- "${fits[0]}" "$output"
printf 'RAM Image: %d bytes, headroom: %d bytes\n' "$size" "$((67108864 - size))"
