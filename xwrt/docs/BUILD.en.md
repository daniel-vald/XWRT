# Building XWRT 26.12.22 XR10000 R18

[Русский](BUILD.md) · **English**

XWRT uses the `qualcommbe/ipq95xx` target, the `DEVICE_xiaomi_be10000` profile, AArch64 Cortex-A53 and Linux 6.18.68. Packages use APK and this build's kernel ABI.

| Input | Location |
| --- | --- |
| Pinned OpenWrt, feeds, Linux and board revisions | [Sources and licenses](SOURCES.en.md) |
| DTS, PPE integration, ath12k and SFP | [Board sources](../sources/be10000), [board patches](../src/be10000), [Linux 6.18.68 series](../src/k6.18.68) |
| XWRT tools and applications | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [indicators](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI and services](../src/be10000/product-root) |
| Configuration and hashes | [XWRT configuration](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [input images](../sources/xr10000-26.12.22/base/SHA256SUMS), [application archives](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

This guide was validated on the third build of R18. Use the [pinned source revision](https://github.com/daniel-vald/XWRT/tree/272ad0a436860797174b3e6bf98558d6fc121b0e) and [two input archives on the build-inputs branch](https://github.com/daniel-vald/XWRT/tree/40521ceb0b679150d7dd8db7ec60789bb1520d30/R18).

## Full build from source

To compile Linux, the toolchain, OpenWrt packages, NAND and RAM FIT, use Ubuntu on a case-sensitive filesystem. Use Python 3.12+ and a new directory without spaces on a disk with enough free space for the toolchain, sources and intermediate files. Install the Ubuntu prerequisites.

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
git checkout --detach 272ad0a436860797174b3e6bf98558d6fc121b0e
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

On 23 December 2026 the clean GitHub clone build was validated on Ubuntu 26.04.1 ARM64 with eight vCPUs. It produced a 66.69 MB NAND image and a 56.84 MB recovery FIT. All 335 NAND package names and 301 full versions matched, including the R18 kernel ABI. The remaining 34 versions are base-files and LuCI packages with different Git-derived identifiers. RAM contains 323 packages. The model, FIT, SquashFS, signature, all kmod ABI dependencies and image SHA-256 values were checked. Validation took place in the build environment without booting the router. After moving the two input ZIPs to the build-inputs branch, another clean clone of the pinned revision successfully downloaded and verified the identical archives and prepared the source tree.
