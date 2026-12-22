# Building XWRT XR10000

[Русский](BUILD.md) · **English**

XWRT uses the `qualcommbe/ipq95xx` target, the `DEVICE_xiaomi_be10000` profile, AArch64 Cortex-A53 and Linux 6.18.68. Packages use APK and this build's kernel ABI.

| Input | Location |
| --- | --- |
| Pinned OpenWrt, feeds, Linux and board revisions | [Sources and licenses](SOURCES.en.md) |
| DTS, PPE integration, ath12k and SFP | [Board sources](../sources/be10000), [board patches](../src/be10000), [Linux 6.18.68 series](../src/k6.18.68) |
| XWRT tools and applications | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [indicators](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI and services](../src/be10000/product-root) |
| Configuration and hashes | [XWRT configuration](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [input images](../sources/xr10000-26.12.22/base/SHA256SUMS), [application archives](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

The source tree for the published build 3 image is pinned at [`XWRT_26.12.22_XR10000-R18-build3`](https://github.com/daniel-vald/XWRT/tree/XWRT_26.12.22_XR10000-R18-build3). The [source ZIP at this tag](https://github.com/daniel-vald/XWRT/archive/refs/tags/XWRT_26.12.22_XR10000-R18-build3.zip) is available for reproducing the published release. For full compilation, use the corrected workflow on the current `main` branch.

## Full build from source

To compile Linux, the toolchain, OpenWrt packages, NAND and RAM FIT, use Ubuntu on a case-sensitive filesystem. For build 3 use the current `main` branch with the corrected R18 source preparation scripts. Use Python 3.12+ and a new directory without spaces on a disk with enough free space for the toolchain, sources and intermediate files. Install the Ubuntu prerequisites.

```sh
sudo apt update
sudo apt install build-essential bc bison flex gawk gettext git gperf cpio curl file \
  ca-certificates diffutils patch tar \
  libelf-dev libncurses-dev libssl-dev python3 python3-dev python3-setuptools \
  rsync unzip wget zlib1g-dev zstd pahole kmod squashfs-tools \
  device-tree-compiler u-boot-tools
```

Run the following as an unprivileged user.

```sh
git clone --filter=blob:none --single-branch https://github.com/daniel-vald/XWRT.git
cd XWRT
work="$(dirname "$PWD")/xwrt-r18-build"
bash xwrt/src/k6.18.68/r18/prepare_source.sh "$work"
bash xwrt/src/k6.18.68/r18/compile_source.sh "$work"
bash xwrt/src/k6.18.68/r18/finish_source.sh "$work"
(cd "$work/output" && sha256sum -c SHA256SUMS)
```

[`prepare_source.sh`](../src/k6.18.68/r18/prepare_source.sh) creates the working tree and carries out the following steps.

1. Downloads the two R18 input archives and the official MiWiFi 1.1.16 RC01 firmware. Verifies the SHA-256 values of the archives and extracted files.
2. Creates a separate OpenWrt tree at commit `2e42fc0fd297ffd7290d438edd038efcb2a629d6` and records its revision in `.xwrt-openwrt-revision`.
3. Fetches the pinned Packages and LuCI revisions into `$work/feeds/`, records the actual full commit hashes in each feed's `.xwrt-revision`, and builds `po2lmo`. Links the local directories in `feeds.conf` using `src-link`. After `./scripts/feeds update packages luci`, runs `stage_web.py "$work/openwrt"`, followed by `./scripts/feeds install -a`.
4. Applies `kernel-6.18.patch`, selected OpenWrt generic patches from `$work/inputs/openwrt-0e2b0b68295c.patch`, and `ppe-conntrack.patch`. The file `openwrt-0e2b0b68295c.patch` is part of the main build-inputs ZIP. The exclusions for the generic kernel patches are specified in the script.
5. Copies `BUILD.config` to `.config` and runs `r10/stage.py "$work/openwrt" --from-source`. This mode accounts for the prepared DTS, MAC addresses, Wi-Fi and firewall4 changes. The script applies `r11/pppossh-service-home.patch` directly. Next, `r18/stage.py "$work/openwrt"` updates mac80211 from r82 to r83 and adds three ath12k patches.
6. Stages pinned build 3 package recipe updates, the factory BDF, AdGuard Home 1.0.3, LuCI and OTA changes. Selects the `xiaomi_be10000` profile, includes 6in4, Fail2ban and NFC in ROM and runs `make defconfig`.

[`compile_source.sh`](../src/k6.18.68/r18/compile_source.sh) runs `make -j"$(nproc)" download V=s` and the complete NAND compilation with `CONFIG_TARGET_ROOTFS_INITRAMFS=`. It then creates a separate recovery root from the newly built packages, excluding Fail2ban and its Python dependencies as in the pinned R17 RAM FIT, and runs `make target/linux/install CONFIG_TARGET_ROOTFS_SQUASHFS=`. This keeps the uncompressed RAM Image within the 67.1 MB U-Boot limit while retaining the complete NAND package set.

[`finish_source.sh`](../src/k6.18.68/r18/finish_source.sh) takes the NAND and RAM FIT from `bin/targets/qualcommbe/ipq95xx/`, creates a separate local signing key pair and checks the signed sysupgrade. The `$work/output/` directory contains `XWRT_26.12.22_XR10000-local.bin`, `recovery.itb`, `SHA256SUMS` and the local build keys. Keep the private key secure. Configure trust in its public key and check `sysupgrade -T` before installing the local build.

The official release was assembled from pinned R17 binary inputs with updated R18 packages. Full compilation regenerates the kernel, APKs and firmware signature. The local image has different checksums from the official release. The archive includes several pinned third-party binary applications and radio data. The local image can be verified without the maintainer's private key.

On 23 December 2026 the clean GitHub clone build was validated on Ubuntu 26.04.1 ARM64 with eight vCPUs. It produced a 66.69 MB NAND image and a 56.84 MB recovery FIT. All 335 NAND package names and 301 full versions matched, including the R18 kernel ABI. The remaining 34 versions are base-files and LuCI packages with different Git-derived identifiers. RAM contains 323 packages. The model, FIT, SquashFS, signature, all kmod ABI dependencies and image SHA-256 values were checked. Validation took place in the build environment without booting the router.

## Downloading the build inputs

The remaining build instructions describe reconstructing the published R18 from the R17 image and pinned APKs. The full compilation workflow above downloads its own inputs.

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
