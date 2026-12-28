#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if (( $# < 2 || $# > 3 )); then
    echo "Usage: $0 BUILT_OPENWRT_TREE NEW_PAGES_DIRECTORY [RELEASE_DIRECTORY]" >&2
    exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
tree=$(realpath "$1")
pages=$(realpath -m "$2")
apk=$tree/staging_dir/host/bin/apk
abi=$(cat "$tree/staging_dir/target-aarch64_cortex-a53_musl/kernel.version")
if [[ ! $abi =~ ^(6\.18\.71)~([0-9a-f]{32})-r([0-9]+)$ ]]; then
    echo "Unexpected kernel package version: $abi" >&2
    exit 1
fi
directory=${BASH_REMATCH[1]}-${BASH_REMATCH[3]}-${BASH_REMATCH[2]}
release=${3:-XWRT_26.12.26_XR10000-R20-build3}
if [[ ! $release =~ ^XWRT_[0-9.]+_XR10000-R[0-9]+-build[0-9]+$ ]]; then
    echo "Invalid feed release directory: $release" >&2
    exit 1
fi
relative=targets/qualcommbe/ipq95xx/kmods/$release/$directory
dest=$pages/$relative
rom=$tree/build_dir/target-aarch64_cortex-a53_musl/root-qualcommbe
url=https://daniel-vald.github.io/XWRT/$relative/packages.adb
grep -qxF "$url" "$rom/etc/apk/repositories.d/distfeeds.list"
cmp "$tree/public-key.pem" "$rom/etc/apk/keys/public-key.pem"
if [[ -e $dest ]]; then
    echo "Feed already exists: $dest" >&2
    exit 1
fi

mkdir -p "$(dirname "$dest")"
pending=$(mktemp -d "$(dirname "$dest")/.feed.XXXXXX")
trap 'rm -rf -- "$pending"' EXIT

mapfile -d '' -t modules < <(
    find "$tree/bin" -type f \( -name 'kmod-*.apk' -o -name 'r8152-firmware-*.apk' \) -print0
)
if (( ${#modules[@]} == 0 )); then
    echo "No APK kernel modules in the build output" >&2
    exit 1
fi
for module in "${modules[@]}"; do
    name=${module##*/}
    if [[ -e $pending/$name ]]; then
        cmp "$module" "$pending/$name"
    else
        cp "$module" "$pending/"
    fi
done
while IFS= read -r name; do
    compgen -G "$pending/$name-[0-9]*.apk" > /dev/null
done < "$here/base/feed-packages"

(
    cd "$pending"
    "$apk" --keys-dir "$tree" verify ./*.apk
    "$apk" --keys-dir "$tree" mkndx \
        --sign "$tree/private-key.pem" --output packages.adb ./*.apk
    "$apk" --keys-dir "$tree" verify packages.adb
    "$apk" --keys-dir "$tree" adbdump --format json packages.adb > index.json
    python3 "$here/verify-feed.py" index.json "$abi"
    mapfile -t requested < "$here/base/feed-packages"
    "$apk" --root "$rom" --no-network --cache=no --logfile=no \
        --repositories-file /dev/null --repository "$pending/packages.adb" \
        add --simulate "${requested[@]}"
    sha256sum ./*.apk packages.adb > SHA256SUMS
)

touch "$pages/.nojekyll"
mv "$pending" "$dest"
printf '%s\n' "$url"
