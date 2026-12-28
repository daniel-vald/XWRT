#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 5 && $# != 7 ]]; then
    echo "Usage: $0 NATIVE_SYSUPGRADE RAM_FIT MIGRATION_ZIP CHANGES_JSON NEW_OUTPUT_DIR [REVISION BUILD]" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
src=$(cd "$here/.." && pwd)
repo=$(dirname "$src")
native=$1
recovery=$2
migration=$3
changes=$4
output=$5
revision=${6:-20}
build=${7:-8}
key=${XWRT_SIGNING_KEY:-$repo/signing/private/KEY_XWRT_XR10000}
pub=$repo/signing/KEY_XWRT_XR10000.pub
release=XWRT_26.12.26_XR10000
parent=$(cd "$(dirname "$output")" && pwd)
destination=$parent/$(basename "$output")
test ! -e "$destination"
temporary=$(mktemp -d "$parent/.xwrt-release.XXXXXX")
output=$temporary/release
stage=$temporary/build
mkdir "$output" "$stage"
trap 'rm -rf -- "$temporary"' EXIT

python3 - "$migration" <<'PY'
import hashlib
import sys

with open(sys.argv[1], "rb") as stream:
    if hashlib.file_digest(stream, "sha256").hexdigest() != (
        "0f32ae63ef070809e62de34282b3347ab32513783b323168ae0d6c3646c51093"
    ):
        raise SystemExit("Unexpected Factory migration ZIP")
PY

tar -xOf "$native" sysupgrade-xiaomi_be10000/root > "$stage/root.squashfs"
python3 "$src/be10000/sign_rootfs.py" "$native" "$stage/root.squashfs" "$stage/$release.bin" \
    --secret-key "$key.sec" --public-key "$pub" --certificate "$key.ucert" \
    --base-sha256 "$(shasum -a 256 "$native" | cut -d' ' -f1)" \
    --release-version 26.12.26_XR10000 --ota-revision "$revision" --ota-build "$build"
(
    cd "$stage"
    shasum -a 256 "$release.bin" > SHA256SUMS
    zip -q "$output/$release.zip" "$release.bin" SHA256SUMS
)
cp "$stage/$release.bin" "$output/"
cp "$migration" "$output/XWRT_XR10000_STOCK_MIGRATION.zip"
cp "$recovery" "$output/recovery.itb"
python3 "$src/be10000/ota/make_manifest.py" "$output/$release.zip" "$key.sec" "$pub" "$output" \
    --changes "$changes"
(
    cd "$output"
    shasum -a 256 "$release.bin" "$release.zip" XWRT_XR10000_STOCK_MIGRATION.zip \
        recovery.itb XWRT-OTA.json XWRT-OTA.json.sig > SHA256SUMS
)

mv -- "$output" "$destination"
