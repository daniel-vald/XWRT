# Building XWRT XR10000

[Русский](BUILD.md) · **English**

XWRT uses the `qualcommbe/ipq95xx` target, the `DEVICE_xiaomi_be10000` profile, AArch64 Cortex-A53 and Linux 6.18.68. Packages use APK and this build's kernel ABI.

| Input | Location |
| --- | --- |
| Pinned OpenWrt, feeds, Linux and board revisions | [Sources and licenses](SOURCES.en.md) |
| DTS, PPE integration, ath12k and SFP | [Board sources](../sources/be10000), [board patches](../src/be10000), [Linux 6.18.68 series](../src/k6.18.68) |
| XWRT tools and applications | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [indicators](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI and services](../src/be10000/product-root) |
| Configuration and hashes | [XWRT configuration](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [input images](../sources/xr10000-26.12.22/base/SHA256SUMS), [application archives](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

## Preparing the board tree

Use Linux with a case-sensitive filesystem and the [OpenWrt build prerequisites](https://openwrt.org/docs/guide-developer/build-system/install-buildsystem). The XWRT recipes target a pinned commit from `main`.

```sh
repo=$(git rev-parse --show-toplevel)
build=$(mktemp -d /tmp/xwrt-build.XXXXXX)
inputs="$repo/xwrt/inputs"
board="$repo/xwrt/sources/be10000"
src="$repo/xwrt/src"
git worktree add --detach "$build" 2e42fc0fd297ffd7290d438edd038efcb2a629d6
git -C "$build" rev-parse HEAD > "$build/.xwrt-openwrt-revision"
python3 "$src/be10000/board.py" "$build" "$board" "$inputs/board-xiaomi_be10000.qcn9274"
python3 "$src/be10000/stage_offload.py" "$build" "$board" "$inputs/qcn9274-regdb.bin"
```

The `board-xiaomi_be10000.qcn9274` and `qcn9274-regdb.bin` inputs correspond to `board-2.bin` and `regdb.bin` under `lib/firmware/ath12k/QCN9274/hw2.0/` in the public XWRT image. The scripts check both SHA-256 values before applying changes. Review `git -C "$build" diff` to confirm the RC01 profile was staged.

## XWRT build stages

1. Set up the pinned Packages and LuCI feeds. [stage_web.py](../src/be10000/stage_web.py) adds Russian translations, branding and LuCI changes, including closing unused ubus sessions. [stage_home.py](../src/be10000/stage_home.py) prepares shared XWRT packages and the extroot boot hook. It requires the application archives listed in `inputs.sha256` and `APPLICATIONS.SHA256`. For OpenClash, run `po2lmo openclash.ru.po openclash.ru.lmo` in the [translation directory](../src/home-luci) and put the output in its `root/usr/lib/lua/luci/i18n/` subdirectory.
2. Apply [kernel-6.18.patch](../src/k6.18.68/kernel-6.18.patch), the `target/linux/generic/*` patches from [OpenWrt `0e2b0b68295c`](https://github.com/openwrt/openwrt/commit/0e2b0b68295c89e074ef93cc438fcb95c4ca6b98) except `kernel-6.18` and `hack-6.18/904-debloat_dma_buf.patch`, then [ppe-conntrack.patch](../src/k6.18.68/ppe-conntrack.patch).
3. After installing the feeds, run [r10/stage.py](../src/k6.18.68/r10/stage.py), apply [BUILD.config](../sources/xr10000-26.12.22/base/BUILD.config), then run `make defconfig`, `make download` and `make`. The prepared R9 build tree already has some of the common package and LuCI changes. The staging script checks its expected inputs and stops if they differ.
4. XWRT is rebuilt from the pinned public input images. [repack.py](../src/k6.18.68/r10/repack.py) uses public R9, the R9 RAM FIT and APKs with a matching ABI. [build_fit.sh](../src/k6.18.68/r10/build_fit.sh) produces NAND and RAM FIT images. [sign_rootfs.py](../src/be10000/sign_rootfs.py) packages the signed sysupgrade, and [verify_artifacts.py](../src/be10000/verify_artifacts.py) checks the board, FIT, SquashFS and image contents.

For the public OTA channel, pass matching `--ota-revision` and `--ota-build` values to `repack.py` and `sign_rootfs.py`. Increase the build number when reissuing the same revision. Pass `--changes changes.json` when generating the [signed manifest](../src/be10000/ota/make_manifest.py). The JSON contains two lists of strings, `ru` and `en`.

The ttyd and OpenClash inputs, dashboard archives, public R9 and RAM R9 are separate build inputs. A complete XWRT rebuild from this checkout is still unverified. Use your own signing key for your builds. The XWRT maintainer signs images for the official update channel.

## R18 — factory BDF build

[The R18 inputs](../sources/xr10000-26.12.22/SHA256SUMS) include the signed XWRT R17 image (OTA build 3) and RC01 MiWiFi 1.1.56 or 1.1.16. Apply [r18/stage.py](../src/k6.18.68/r18/stage.py) to the prepared R17 tree and rebuild `package/kernel/mac80211`. Check [the r83 APKs](../sources/xr10000-26.12.22/APK.SHA256SUMS). Run [r18/repack.py](../src/k6.18.68/r18/repack.py) with the R17 image, MiWiFi image, new working directory and `--po2lmo <path to po2lmo> --packages <r83 APK directory> --apk <path to apk> --build 2`. It verifies the inputs, builds the new SquashFS and imports the three factory BDFs. Pass the R17 image hash as `--base-sha256` and `--release-version 26.12.22_XR10000 --ota-revision 18 --ota-build 2` to `sign_rootfs.py`. Image verification uses the 26.12.20 RAM FIT.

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
