#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# XWRT XR10000, DV. Run through stock RC01 root SSH with a verified host backup.
set -eu

fail() {
    echo "STOP: $*" >&2
    exit 1
}

[ "$#" -eq 2 ] || fail 'Usage: sh install.sh /tmp/xwrt-stock --check | --apply-XWRT-RC01'
kit="$1"
case "$2" in
    --check|--apply-XWRT-RC01) ;;
    *) fail 'Specify --check or --apply-XWRT-RC01 explicitly' ;;
esac

sh "$kit/preflight.sh" "$kit" || fail 'Stock preflight failed'
[ -f "$kit/backup-checks.txt" ] || fail 'Verified host backup manifest missing'
for index in 2 3 4 17 18 19 20 23 26; do
    expected=$(awk -v name="mtd$index" '$2 == name {print $1}' "$kit/backup-checks.txt")
    [ "${#expected}" = 64 ] || fail "Missing original partition checksum mtd$index"
    actual=$(nanddump --quiet --omitoob --bb=padbad -f - "/dev/mtd$index" | openssl dgst -sha256 | awk '{print $NF}')
    [ "$actual" = "$expected" ] || fail "Original partition mtd$index differs from backup"
done
printf 'Original bootloader, boot state and board data match the verified backup.\n'

if [ "$2" = --check ]; then
    printf 'Check complete. Use the explicit apply option for a qualified hardware test.\n'
    exit 0
fi

printf 'Writing XWRT MIBIB to mtd2. Keep the router powered.\n'
mtd write "$kit/XWRT_XR10000_MIBIB.bin" /dev/mtd2 || fail 'MIBIB write failed. Keep SSH available.'
mtd verify "$kit/XWRT_XR10000_MIBIB.bin" /dev/mtd2 || fail 'MIBIB verification failed. Keep SSH available.'
printf 'Writing XWRT U-Boot to mtd18.\n'
mtd write "$kit/XWRT_XR10000_UBOOT.bin" /dev/mtd18 || fail 'U-Boot write failed. Keep SSH available.'
mtd verify "$kit/XWRT_XR10000_UBOOT.bin" /dev/mtd18 || fail 'U-Boot verification failed. Keep SSH available.'
sync
printf 'Both writes verified. Cold-start with the physical Reset button held to enter XWRT XR10000 Recovery.\n'
