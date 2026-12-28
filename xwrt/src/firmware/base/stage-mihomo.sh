#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_OPENWRT_TREE" >&2
    exit 2
fi

cd "$1"
version=1.19.36
name=mihomo-linux-arm64-v$version.gz
sha256=8ded8c0519e8c10cecdc0e41f1317e798c47947f7337c91a562600ab3ce60925
archive=$PWD/dl/$name
recipe=package/xwrt-home/Makefile
core=package/xwrt-home/payload/mihomo/etc/openclash/core/clash_meta
grep -qx '  VERSION:=1.19.35-r1' "$recipe"
mkdir -p dl
if [[ ! -f $archive ]]; then
    curl -fsSL --retry 4 "https://github.com/MetaCubeX/mihomo/releases/download/v$version/$name" \
        -o "$archive.download"
    printf '%s  %s\n' "$sha256" "$archive.download" | sha256sum -c
    mv "$archive.download" "$archive"
fi
printf '%s  %s\n' "$sha256" "$archive" | sha256sum -c
trap 'rm -f -- "$core.new"' EXIT
gzip -dc "$archive" > "$core.new"
chmod 755 "$core.new"
reported=$("$core.new" -v)
[[ $reported == *"Mihomo Meta v$version "* ]]
mv "$core.new" "$core"
sed -i "s/^  VERSION:=1\.19\.35-r1$/  VERSION:=$version-r1/" "$recipe"
