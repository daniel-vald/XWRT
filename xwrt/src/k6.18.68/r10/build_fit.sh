#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
set -eu
[ "$#" = 3 ] || { echo "Usage: $0 OPENWRT_TREE RAM_CPIO OUTPUT_DIRECTORY" >&2; exit 2; }
tree=$(realpath "$1")
cpio=$(realpath "$2")
mkdir -p "$3"
output=$(realpath "$3")
[ -s "$cpio" ]
[ ! -e "$output/nand.fit" ] && [ ! -e "$output/ram.itb" ]
cd "$tree"
export PATH="$tree/staging_dir/host/bin:$PATH"
export FORCE_UNSAFE_CONFIGURE=1
export SOURCE_DATE_EPOCH=$(cat version.date)
make -j8 V=s target/linux/install CONFIG_TARGET_ROOTFS_SQUASHFS= CONFIG_EXTERNAL_CPIO="$cpio"

kdir="$tree/build_dir/target-aarch64_cortex-a53_musl/linux-qualcommbe_ipq95xx"
cp "$kdir/image-ipq9570-be10000.dtb" "$output/nand.dtb"
fdtput -t s "$output/nand.dtb" / model 'Xiaomi Router 10000'
libdeflate-gzip -12 -c "$kdir/Image" > "$output/nand.Image.gz"
sh scripts/mkits.sh -D xiaomi_be10000 -o "$output/nand.its" -k "$output/nand.Image.gz" \
    -d "$output/nand.dtb" -C gzip -a 0x41000000 -e 0x41000000 -c config@al02-c4 -A arm64 -v 6.18.68
mkimage -f "$output/nand.its" "$output/nand.fit"

# Use the verified build's RAM payload and update its model and FIT hashes.
ram=$(find "$kdir/tmp" -maxdepth 1 -name 'xwrt-26.12.20-*-xiaomi_be10000-initramfs-uImage.itb' -print)
[ -f "$ram" ]
dumpimage -T flat_dt -p 0 -o "$output/ram.Image.lzma" "$ram"
dumpimage -T flat_dt -p 1 -o "$output/ram.dtb" "$ram"
fdtput -t s "$output/ram.dtb" / model 'Xiaomi Router 10000'
sh scripts/mkits.sh -D xiaomi_be10000 -o "$output/ram.its" -k "$output/ram.Image.lzma" \
    -d "$output/ram.dtb" -C lzma -a 0x70000000 -e 0x70000000 -c config@al02-c4 -A arm64 -v 6.18.68
mkimage -f "$output/ram.its" "$output/ram.itb"
