#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 PREPARED_OPENWRT_TREE" >&2
    exit 2
fi

packages=$(realpath "$1/feeds/packages")
luci=$(realpath "$1/feeds/luci")
packages_revision=79221314bf618d8b267bc4b82cdf421315a2b9fc
luci_revision=39d730bd1e6a32f8503e93ae5248e7ffdb13b86c

git -C "$packages" fetch --depth=1 --no-tags origin "$packages_revision"
git -C "$packages" restore --worktree --source="$packages_revision" -- \
    lang/ruby net/ddns-scripts utils/zsh

git -C "$luci" fetch --depth=1 --no-tags origin "$luci_revision"
stamp=$(git -C "$luci" show -s --format=%ct "$luci_revision")
version=$(printf '%s.%05d~%.7s' "$(date -u -d "@$stamp" +%y.%j)" \
    "$((stamp % 86400))" "$luci_revision")
for application in applications/{luci-app-firewall,luci-app-package-manager} libs/luci-lib-uqr; do
    git -C "$luci" restore --worktree --source="$luci_revision" -- "$application"
    sed -i "/^include \.\.\/\.\.\/luci\.mk/i PKG_SRC_VERSION:=$version\nPKG_PO_VERSION:=$version" \
        "$luci/$application/Makefile"
done
