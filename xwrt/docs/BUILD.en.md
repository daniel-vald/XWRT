# Building XWRT XR10000

[Русский](BUILD.md) · **English**

XWRT uses the `qualcommbe/ipq95xx` target, the `DEVICE_xiaomi_be10000` profile, AArch64 Cortex-A53 and Linux 6.18.68. Packages use APK and this build's kernel ABI.

| Input | Location |
| --- | --- |
| Pinned OpenWrt, feeds, Linux and board revisions | [Sources and licenses](SOURCES.en.md) |
| DTS, PPE integration, ath12k and SFP | [Board sources](../sources/be10000), [board patches](../src/be10000), [Linux 6.18.68 series](../src/k6.18.68) |
| XWRT tools and applications | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [indicators](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI and services](../src/be10000/product-root) |
| Configuration and hashes | [XWRT configuration](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [input images](../sources/xr10000-26.12.22/base/SHA256SUMS), [application archives](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

The exact source tree for build 3 is pinned at [`XWRT_26.12.22_XR10000-R18-build3`](https://github.com/daniel-vald/XWRT/tree/XWRT_26.12.22_XR10000-R18-build3). The matching source ZIP and its SHA-256 are available on the [R18 release page](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18).

## Downloading the build inputs

Use Linux with a case-sensitive filesystem, Python 3.12+, `curl`, `unzip`, `squashfs-tools`, `device-tree-compiler` and `u-boot-tools`. For compilation, install the [OpenWrt build prerequisites](https://openwrt.org/docs/guide-developer/build-system/install-buildsystem).

The `main` branch contains the sources and checksums. Binary inputs are available in the [R18 release](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18). Run the following in Bash from the root of your clone:

```sh
repo=$(git rev-parse --show-toplevel)
inputs="$repo/xwrt/inputs"
release_inputs="$inputs/xr10000-26.12.22"
checksums="$repo/xwrt/sources/xr10000-26.12.22/BUILD_INPUTS.SHA256"
download=$(mktemp -d)
release_url=https://github.com/daniel-vald/XWRT/releases/download/XWRT_26.12.22_XR10000-R18
mkdir -p "$inputs"

get_inputs() (
  set -e
  archive="XWRT_26.12.22_XR10000-R18-$1.zip"
  curl -fL --retry 5 --retry-all-errors "$release_url/$archive" -o "$download/$archive"
  cd "$download"
  grep -F "  $archive" "$checksums" | sha256sum -c -
  unzip -oq "$archive" -d "$inputs"
  cd "$inputs"
  sha256sum -c "$1.SHA256SUMS"
)
get_inputs build-inputs
```

The main archive contains the board BDF, `qcn9274-regdb.bin`, OpenClash, ttyd, AdGuard Home, Mihomo, dashboards, pinned APKs and build tools. Its contents are extracted directly into `xwrt/inputs/`. The source tree is staged with the R17 BDF (`5e57e56f…`). The R18 factory BDFs are imported during the SquashFS rebuild.

The archive contains verified `apk`, `po2lmo`, `fwtool`, `ucert`, `usign` and libraries for Ubuntu ARM64 26.04:

```sh
host="$release_inputs/base/host-tools"
export PATH="$host/bin:$PATH"
export LD_LIBRARY_PATH="$host/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
```

On x86-64 and other architectures, use native host tools from the pinned OpenWrt/LuCI tree. Pass their paths to `--apk` and `--po2lmo` and add `fwtool`, `ucert`, `usign` to `PATH`.

## Rebuilding the public contents of R18

The verified procedure reproduces R18 on the R17 kernel ABI with the five r83 APKs from the main archive. Download the signed R17 input (OTA build 3) from its [public release](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.20_XR10000-R17). Download MiWiFi 1.1.16 from Xiaomi. Download the RAM image for FIT verification as well.

```sh
get_inputs recovery
r17_url=https://github.com/daniel-vald/XWRT/releases/download/XWRT_26.12.20_XR10000-R17
r17_zip=XWRT_26.12.20_XR10000.zip
curl -fL --retry 5 --retry-all-errors "$r17_url/$r17_zip" -o "$download/$r17_zip"
(cd "$download" && printf '%s  %s\n' 275537b1420647bd8e28981d7698749093ca856f69156bc179dcbdf11be251d0 "$r17_zip" | sha256sum -c -)
unzip -p "$download/$r17_zip" XWRT_26.12.20_XR10000.bin > "$release_inputs/r17-base.bin"
stock=miwifi_rc01_firmware_d6c13_1.1.16.bin
curl -fL --retry 5 --retry-all-errors "https://cdn.cnbj1.fds.api.mi-img.com/xiaoqiang/rom/rc01/$stock" -o "$release_inputs/$stock"
(cd "$release_inputs" && grep -E '  (r17-base.bin|recovery.itb|miwifi_rc01_firmware_d6c13_1.1.16.bin)$' "$repo/xwrt/sources/xr10000-26.12.22/SHA256SUMS" | sha256sum -c -)
(cd "$release_inputs" && sha256sum -c "$repo/xwrt/sources/xr10000-26.12.22/APK.SHA256SUMS")
```

Build 3 also needs the AdGuard Home archive and six pinned OpenWrt APKs. Download the additional archive from the [build 3 release](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18).

```sh
build3_zip=XWRT_26.12.22_XR10000-R18-build3-inputs.zip
updates="$release_inputs/build3"
mkdir -p "$updates"
curl -fL --retry 5 --retry-all-errors "$release_url/$build3_zip" -o "$download/$build3_zip"
(cd "$download" && grep -F "  $build3_zip" "$repo/xwrt/releases/XWRT_26.12.22_XR10000/SHA256SUMS" | sha256sum -c -)
unzip -oq "$download/$build3_zip" -d "$updates"
(cd "$updates" && sha256sum -c SHA256SUMS)
```

Rebuild the SquashFS as root on Linux to preserve file ownership and special files. In the same environment, run:

```sh
work=$(mktemp -d)
src="$repo/xwrt/src"
python3 "$src/k6.18.68/r18/repack.py" "$release_inputs/r17-base.bin" \
  "$release_inputs/$stock" "$work/repack" --build 3 --updates "$updates" \
  --po2lmo "$(command -v po2lmo)" --packages "$release_inputs/packages" --apk "$(command -v apk)"
cmp "$work/repack/packages.manifest" "$repo/xwrt/releases/XWRT_26.12.22_XR10000/XWRT_26.12.22_XR10000.manifest"
cat "$work/repack/root/etc/xwrt-build-id"
```

The verified rebuild produced the ROM ID `a317d528a02c1f58047a8cef4929fdfc19b68f41f2fe15cd4eb07e4ecd7bb276`. To generate your own signed sysupgrade, create your own key and certificate:

```sh
umask 077
usign -G -s "$work/build.sec" -p "$work/build.pub" -c 'XWRT local build'
chmod 600 "$work/build.sec"
ucert -I -c "$work/build.ucert" -s "$work/build.sec" -p "$work/build.pub"
python3 "$src/be10000/sign_rootfs.py" "$release_inputs/r17-base.bin" \
  "$work/repack/root.squashfs" "$work/XWRT_R18-local.bin" \
  --secret-key "$work/build.sec" --public-key "$work/build.pub" --certificate "$work/build.ucert" \
  --base-sha256 405d19c5a5857697a1275875a20bd5c4369db0938bcda1b38428da7b3ed1ca20 \
  --release-version 26.12.22_XR10000 --ota-revision 18 --ota-build 3
python3 "$src/be10000/verify_artifacts.py" "$work/XWRT_R18-local.bin" "$release_inputs/recovery.itb" \
  --autowan --product --hardware --offload --public-wifi --kernel-version 6.18.68 \
  --release-version 26.12.22_XR10000 --ram-release-version 26.12.20_XR10000
```

The official OTA channel trusts the XWRT maintainer's signature. To run your own build, configure trust in your build key separately and check `sysupgrade -T` on the device.

## Preparing the board tree from source

Use an unprivileged user for normal OpenWrt compilation. The recipes target the pinned `main` commit. Once the main archive has been downloaded:

```sh
build=$(mktemp -d /tmp/xwrt-build.XXXXXX)
board="$repo/xwrt/sources/be10000"
src="$repo/xwrt/src"
git worktree add --detach "$build" 2e42fc0fd297ffd7290d438edd038efcb2a629d6
git -C "$build" rev-parse HEAD > "$build/.xwrt-openwrt-revision"
python3 "$src/be10000/board.py" "$build" "$board" "$inputs/board-xiaomi_be10000.qcn9274"
python3 "$src/be10000/stage_offload.py" "$build" "$board" "$inputs/qcn9274-regdb.bin"
translation="$src/home-luci"
mkdir -p "$translation/root/usr/lib/lua/luci/i18n"
po2lmo "$translation/openclash.ru.po" "$translation/root/usr/lib/lua/luci/i18n/openclash.ru.lmo"
python3 "$src/be10000/stage_home.py" "$build" "$inputs"
git -C "$build" diff --stat
```

The scripts verify pinned SHA-256 values and revisions. Download the [pinned Packages and LuCI revisions](SOURCES.en.md), link them with `src-link` in `feeds.conf` and record each feed revision in its `.xwrt-revision` file before running `stage_web.py`. The update to Linux 6.18.68 uses `kernel-6.18.patch`, the generic patches in `openwrt-0e2b0b68295c.patch` (except `target/linux/generic/kernel-6.18` and `target/linux/generic/hack-6.18/904-debloat_dma_buf.patch`), then `ppe-conntrack.patch`.

The `r10/stage.py` and `r18/stage.py` scripts target prepared trees from previous revisions. To rebuild ath12k from a prepared R17 tree, apply `r18/stage.py <OpenWrt tree>`, then run `make package/kernel/mac80211/clean` and `make -j8 V=s package/kernel/mac80211/compile` in that tree. Use the resulting five `6.18.68.7.2-r83` APKs when running `r18/repack.py`.

To reproduce the R9 base chain, fetch additional inputs with `get_inputs r9-nand`, `get_inputs r9-ram` and `get_inputs base-cpio`. The `release_inputs/base` directory contains `BUILD.config`, APKs, NAND FIT and RAM CPIO. The `r10/repack.py` and `r10/build_fit.sh` scripts build the SquashFS and FIT images using these inputs. A complete compilation of the entire tree from scratch remains unverified. Board staging and the R18 rebuild using published inputs were tested separately.

## Verifying the published sysupgrade

Install OpenWrt's `fwtool`, `usign` and `ucert`. Check the ZIP and extracted `.bin` hashes against the [release checksums](../releases/XWRT_26.12.22_XR10000/README.en.md). From the repository root:

```sh
release=xwrt/releases/XWRT_26.12.22_XR10000
key=xwrt/signing/KEY_XWRT_XR10000.pub
image=XWRT_26.12.22_XR10000.bin
verify_dir=$(mktemp -d)
usign -V -p "$key" -m "$release/XWRT-OTA.json" -x "$release/XWRT-OTA.json.sig"
fwtool -T -s "$verify_dir/image.ucert" "$image" > "$verify_dir/payload.bin"
ucert -V -p "$key" -c "$verify_dir/image.ucert" -m "$verify_dir/payload.bin"
```

For migration from MiWiFi, see the [U-Boot source patches and build script](../src/stock-migration/uboot) and the [component checksums and public signatures](../sources/stock-migration).
