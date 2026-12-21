#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Build the XR10000 APPSBL from a clean, pinned QSDK U-Boot source tree.
set -euo pipefail

[ "$#" -eq 2 ] || { echo 'Usage: build.sh /path/to/clean/u-boot /path/to/output.bin' >&2; exit 1; }
source_dir=$(realpath "$1")
output=$(realpath -m "$2")
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
revision=72f6c8218f6aeab6805f0467e2870550601447c4

[ "$(git -C "$source_dir" rev-parse HEAD)" = "$revision" ]
[ -z "$(git -C "$source_dir" status --porcelain)" ]
[ ! -e "$output" ]
mkdir -p "$(dirname "$output")"
cd "$source_dir"
git apply --check "$here/0001-xwrt-xr10000.patch"
git apply "$here/0001-xwrt-xr10000.patch"
cp "$here/xr10000.dts" arch/arm/dts/ipq9574-xwrt-xr10000.dts
cp "$here/xr10000_defconfig" configs/ipq9574_xwrt_xr10000_defconfig
cp "$here/xwrt_factory.h" include/xwrt_factory.h
mkdir -p failsafe/html/xwrt
cp "$here/index.html" "$here/404.html" failsafe/html/xwrt/

export ARCH=arm CROSS_COMPILE=arm-linux-gnueabi- LOCALVERSION=
export SOURCE_DATE_EPOCH=$(git show -s --format=%ct HEAD)
make ipq9574_xwrt_xr10000_defconfig
make -j"${JOBS:-8}" KCFLAGS='-std=gnu11 -Wno-error -fcommon'
work=$(mktemp -d "$(dirname "$output")/.xr10000-uboot.XXXXXX")
trap 'rm -r -- "$work"' EXIT
arm-linux-gnueabi-strip -o "$work/uboot.strip" u-boot
python3 tools/elftombn_py3.py -f "$work/uboot.strip" -o "$work/uboot.bin" -v 6 -a ipq9574
mv "$work/uboot.bin" "$output"
sha256sum "$output"
