#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [[ $# != 2 || $EUID == 0 ]]; then
    echo "Usage (as an unprivileged user): $0 {prepare|compile|finish} WORK_DIRECTORY" >&2
    exit 2
fi

src=$(cd "$(dirname "$0")" && pwd)
recipe="$src/firmware"
repo=$(git -C "$src" rev-parse --show-toplevel)
work=$(realpath -m "$2")
tree="$work/openwrt"
release=26.12.26_XR10000
jobs=${JOBS:-$(nproc)}

prepare() (
    test ! -e "$work"
    local legacy base_revision=272ad0a436860797174b3e6bf98558d6fc121b0e
    local base_tag=XWRT_26.12.22_XR10000-R18-build3
    local base_build=ea72fd3847406f1e833e5132888ecab706c3ac6f
    git -C "$repo" fetch --filter=blob:none --no-tags origin "$base_revision" "$base_build"
    if git -C "$repo" show-ref --verify --quiet "refs/tags/$base_tag"; then
        test "$(git -C "$repo" rev-parse "$base_tag^{commit}")" = "$base_build"
    else
        git -C "$repo" tag "$base_tag" "$base_build"
    fi
    legacy=$(mktemp -d "$(dirname "$work")/.xwrt-base.XXXXXX")
    cleanup_base() {
        git -C "$repo" worktree remove --force "$legacy"
    }
    git -C "$repo" worktree add --detach "$legacy" "$base_revision"
    trap cleanup_base EXIT
    bash "$legacy/xwrt/src/k6.18.68/r18/prepare_source.sh" "$work"
    bash "$recipe/base/stage.sh" "$tree"
    bash "$recipe/stage.sh" "$tree"
    git -C "$repo" rev-parse HEAD > "$work/xwrt-source-revision"
    cleanup_base
    trap - EXIT
)

check_source() {
    test -s "$work/xwrt-source-revision"
    test "$(cat "$work/xwrt-source-revision")" = "$(git -C "$repo" rev-parse HEAD)"
}

compile() {
    check_source
    export FORCE_UNSAFE_CONFIGURE=1
    make -C "$tree" -j"$jobs" V=s download
    make -C "$tree" -j"$jobs" V=s CONFIG_SIGN_EACH_PACKAGE=y CONFIG_TARGET_ROOTFS_INITRAMFS=
    JOBS="$jobs" bash "$recipe/build_recovery.sh" "$tree" "$work/recovery-root" "$work/recovery.itb"
}

finish() (
    check_source
    export PATH="$tree/staging_dir/host/bin:$PATH"
    export LD_LIBRARY_PATH="$tree/staging_dir/host/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

    shopt -s nullglob
    local images=("$tree"/bin/targets/qualcommbe/ipq95xx/*-xiaomi_be10000-squashfs-sysupgrade.bin)
    if (( ${#images[@]} != 1 )) || [[ ! -s "$work/recovery.itb" ]]; then
        echo "Expected one BE10000 sysupgrade and a recovery FIT from compile" >&2
        return 1
    fi

    local native=${images[0]} stage output="$work/output" image="XWRT_${release}-local.bin"
    test ! -e "$output"
    umask 077
    stage=$(mktemp -d "$work/.xwrt-output.XXXXXX")
    cleanup_output() {
        rm -rf -- "$stage"
    }
    trap cleanup_output EXIT
    usign -G -s "$stage/build.sec" -p "$stage/build.pub" -c 'XWRT local build'
    chmod 600 "$stage/build.sec"
    ucert -I -c "$stage/build.ucert" -s "$stage/build.sec" -p "$stage/build.pub"
    tar -xOf "$native" sysupgrade-xiaomi_be10000/root > "$stage/root.squashfs"
    python3 "$src/be10000/sign_rootfs.py" "$native" "$stage/root.squashfs" "$stage/$image" \
        --secret-key "$stage/build.sec" --public-key "$stage/build.pub" --certificate "$stage/build.ucert" \
        --base-sha256 "$(sha256sum "$native" | cut -d ' ' -f1)" --release-version "$release" \
        --ota-revision "$(cat "$tree/package/xwrt-home/payload/xwrt-home/etc/xwrt-ota-revision")" \
        --ota-build "$(cat "$tree/package/xwrt-home/payload/xwrt-home/etc/xwrt-ota-build")"
    fwtool -T -s "$stage/image.ucert" "$stage/$image" > "$stage/signed-payload.bin"
    ucert -V -p "$stage/build.pub" -c "$stage/image.ucert" -m "$stage/signed-payload.bin"
    rm -- "$stage/root.squashfs" "$stage/image.ucert" "$stage/signed-payload.bin"

    local release_check
    case "$(cat "$tree/package/xwrt-home/payload/xwrt-home/etc/xwrt-ota-revision")" in
        20) release_check=--r20 ;;
        21) release_check=--r21 ;;
        *) echo "Unsupported XWRT release revision" >&2; return 1 ;;
    esac
    cp -- "$work/recovery.itb" "$stage/recovery.itb"
    python3 "$src/be10000/verify_artifacts.py" "$stage/$image" "$stage/recovery.itb" \
        --autowan --product --hardware --offload --public-wifi "$release_check" --kernel-version 6.18.71 \
        --release-version "$release" --ram-release-version "$release"
    (cd "$stage" && sha256sum "$image" recovery.itb > SHA256SUMS && sha256sum -c SHA256SUMS)
    mv -- "$stage" "$output"
    trap - EXIT
)

case "$1" in
    prepare) prepare ;;
    compile) compile ;;
    finish) finish ;;
    *) echo "Unknown build step: $1" >&2; exit 2 ;;
esac
