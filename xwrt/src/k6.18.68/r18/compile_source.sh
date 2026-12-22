#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 || $EUID == 0 ]]; then
    echo "Usage (as the build user): $0 WORK_DIRECTORY" >&2
    exit 2
fi
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
work=$(realpath "$1")
tree="$work/openwrt"
src="$repo/xwrt/src/k6.18.68/r18"
jobs=$(nproc)
export FORCE_UNSAFE_CONFIGURE=1

# Build the full NAND first, using the normal OpenWrt package installation.
make -C "$tree" -j"$jobs" download V=s
make -C "$tree" -j"$jobs" V=s CONFIG_TARGET_ROOTFS_INITRAMFS=

shopt -s nullglob
roots=("$tree"/build_dir/target-*/root-qualcommbe)
if [[ ${#roots[@]} != 1 ]]; then
    echo "Expected exactly one installed qualcommbe NAND root" >&2
    exit 1
fi
ram_root="$work/recovery-root"
python3 "$src/prepare_recovery.py" "${roots[0]}" "$ram_root" --apk "$tree/staging_dir/host/bin/apk"

# Use OpenWrt's native initramfs generator, including /init and device nodes.
# The separate package selection stays below U-Boot's 64 MiB image limit.
make -C "$tree" -j"$jobs" V=s target/linux/install CONFIG_TARGET_ROOTFS_SQUASHFS= TARGET_DIR="$ram_root"
