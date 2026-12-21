#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Run on stock RC01 using root SSH. This only reads files and NAND metadata.
set -eu

fail() {
    echo "STOP: $*" >&2
    exit 1
}

[ "$#" -eq 1 ] || fail 'Usage: sh preflight.sh --layout-only | /tmp/xwrt-stock'
[ "$(id -u)" = 0 ] || fail 'Root SSH is required'
model=$(uci -q -c /usr/share/xiaoqiang get xiaoqiang_version.version.HARDWARE) || fail 'Stock hardware ID unavailable'
[ "$model" = RC01 ] || fail "Unexpected stock hardware: $model"
version=$(uci -q -c /usr/share/xiaoqiang get xiaoqiang_version.version.ROM) || fail 'Stock version unavailable'
printf 'MiWiFi RC01 %s\n' "$version"

# Ensure both the write and the verification operations exist before any write.
for tool in mtd nanddump openssl nvram; do
    command -v "$tool" >/dev/null 2>&1 || fail "Stock tool unavailable: $tool"
done
mtd_help=$(mtd -h 2>&1 || true)
printf '%s\n' "$mtd_help" | grep -q 'verify <imagefile>' || fail 'Stock mtd verify unavailable'
nanddump_help=$(nanddump --help 2>&1 || true)
for option in --omitoob --noecc --oob --bb; do
    printf '%s\n' "$nanddump_help" | grep -q -- "$option" || fail "Stock nanddump option unavailable: $option"
done

partition() {
    local index="$1" name="$2" bytes="$3" offset="$4" dir="/sys/class/mtd/mtd$1"
    [ -r "$dir/name" ] && [ -c "/dev/mtd$index" ] || fail "Missing raw MTD $index"
    [ "$(tr '[:upper:]' '[:lower:]' < "$dir/name")" = "$name" ] || fail "Unexpected MTD $index name"
    [ "$(cat "$dir/type")" = nand ] || fail "MTD $index is not NAND"
    [ "$(cat "$dir/size")" = "$bytes" ] || fail "Unexpected MTD $index size"
    [ "$(cat "$dir/erasesize")" = 131072 ] && [ "$(cat "$dir/writesize")" = 2048 ] || fail "Unexpected NAND geometry on MTD $index"
    if [ -r "$dir/offset" ]; then
        [ "$(cat "$dir/offset")" = "$offset" ] || fail "Unexpected MTD $index offset"
    fi
}

partition 2 0:mibib 1048576 3145728
partition 3 0:bootconfig 524288 4194304
partition 4 0:bootconfig1 524288 4718592
partition 17 0:appsblenv 524288 17825792
partition 18 0:appsbl 1572864 18350080
partition 19 0:appsbl_1 1572864 19922944
partition 20 0:art 1310720 21495808
partition 23 0:license 262144 24379392
partition 24 rootfs 62914560 24641536
partition 25 rootfs_1 62914560 87556096
partition 26 bdata 262144 150470656
partition 27 crash 262144 150732800
partition 28 crash_syslog 262144 150994944
partition 29 overlay 73400320 151257088

for index in 2 3 4 17 18 19 24 25; do
    path="/sys/class/mtd/mtd$index/bad_blocks"
    [ -r "$path" ] || fail "Bad-block counter unavailable on MTD $index"
    [ "$(cat "$path")" = 0 ] || fail "Bad blocks on MTD $index; individual recovery procedure required"
done

check_file() {
    local file="$1" size="$2" expected="$3" actual
    [ -f "$file" ] || fail "Missing $file"
    [ "$(wc -c < "$file" | tr -d '[:space:]')" = "$size" ] || fail "Wrong length of $file"
    actual=$(openssl dgst -sha256 "$file" | awk '{print $NF}')
    [ "$actual" = "$expected" ] || fail "SHA-256 mismatch for $file"
}

slot=$(nvram get flag_boot_rootfs) || fail 'Current boot slot unavailable'
case "$slot" in
    0|1) ;;
    *) fail "Unexpected stock boot slot: $slot" ;;
esac
printf 'Stock partition layout passed. Current boot slot: %s\n' "$slot"
[ "$1" != --layout-only ] || exit 0
check_file "$1/XWRT_XR10000_MIBIB.bin" 262144 3d05f0139a8b551ed955b0aa1a20d9e4442da0ae83cba2fe5d644449e7062cc2
check_file "$1/XWRT_XR10000_UBOOT.bin" 580624 c7847ffbd70f27086777ff9f7ee8b6609787208963f7bdc91ffcb55c534a26e2
printf 'XWRT MIBIB and U-Boot SHA-256 passed.\n'
printf 'Save and verify a full stock backup before proceeding.\n'
