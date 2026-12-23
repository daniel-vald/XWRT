#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Rebuild the R18 TLS libraries and uclient-fetch as one package set.
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_OPENWRT_TREE" >&2
    exit 2
fi
cd "$1"

ustream=package/libs/ustream-ssl/Makefile
uclient=package/libs/uclient/Makefile
# Accept the pinned R17 recipe and the R18 build 3 source recipe.
if grep -qx 'PKG_SOURCE_VERSION:=99f1c0db5a729f615bc5114b3b52fd8ac8083f34' "$ustream"; then
    grep -qx 'PKG_MIRROR_HASH:=631ce829a510895cdf0bcfa48970e963e6c910ccd09718b90d85e455ec35f290' "$ustream"
    sed -i \
        -e 's/^PKG_SOURCE_DATE:=2026-03-01$/PKG_SOURCE_DATE:=2026-12-16/' \
        -e 's/^PKG_SOURCE_VERSION:=99f1c0db5a729f615bc5114b3b52fd8ac8083f34$/PKG_SOURCE_VERSION:=56be6cb483d6dc241a46a01b477e45af062123dd/' \
        -e 's/^PKG_MIRROR_HASH:=631ce829a510895cdf0bcfa48970e963e6c910ccd09718b90d85e455ec35f290$/PKG_MIRROR_HASH:=7d9f3fa300f5f9148bd6ef99e05b4ef8da1a7c14d574e80540083d0f8ea2ea4a/' "$ustream"
fi
grep -qx 'PKG_SOURCE_DATE:=2026-12-16' "$ustream"
grep -qx 'PKG_SOURCE_VERSION:=56be6cb483d6dc241a46a01b477e45af062123dd' "$ustream"
grep -qx 'PKG_MIRROR_HASH:=7d9f3fa300f5f9148bd6ef99e05b4ef8da1a7c14d574e80540083d0f8ea2ea4a' "$ustream"
grep -qx 'PKG_SOURCE_VERSION:=33d346a888bd55b785b55722373b8ba1708e74f2' "$uclient"
grep -qx 'PKG_SOURCE_DATE:=2026-12-14' "$uclient"
grep -qx 'PKG_MIRROR_HASH:=52465ea70db920c1010eae0e4f528e10356e22867cecce464d263ad41ee5be30' "$uclient"
grep -Eq '^PKG_RELEASE:=[12]$' "$ustream"
grep -Eq '^PKG_RELEASE=[23]$' "$uclient"
grep -qx 'CONFIG_PACKAGE_libustream-mbedtls=y' .config
grep -qx 'CONFIG_PACKAGE_libuclient=y' .config
grep -qx 'CONFIG_PACKAGE_uclient-fetch=y' .config
sed -i 's/^PKG_RELEASE:=1$/PKG_RELEASE:=2/' "$ustream"
sed -i 's/^PKG_RELEASE=2$/PKG_RELEASE=3/' "$uclient"

# Reinstall the new header before a clean compilation of its consumer.
make package/libs/ustream-ssl/clean
make -j"$(nproc)" V=s package/libs/ustream-ssl/compile
grep -q 'int pending_write;' staging_dir/target-aarch64_cortex-a53_musl/usr/include/libubox/ustream-ssl.h
make package/libs/uclient/clean
make -j"$(nproc)" V=s package/libs/uclient/compile
