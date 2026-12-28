# Building XWRT 26.12.26 XR10000

[Русский](BUILD.md) · **English**

For Xiaomi Router 10000 (RC01). The OpenWrt target is `qualcommbe/ipq95xx`, the device profile is `DEVICE_xiaomi_be10000` and the kernel is Linux 6.18.71 LTS. The script builds a sysupgrade image and a RAM recovery FIT.

| Component | Source |
| --- | --- |
| OpenWrt, kernel, feeds and board code | [Sources and licenses](SOURCES.en.md) |
| Build recipe and image checks | [Build script](../src/build-from-source.sh) · [Image verification](../src/be10000/verify_artifacts.py) |
| Installation on Xiaomi Router 10000 | [Installation guide](INSTALL.en.md) |

## Full build from source

Use ARM64 Ubuntu 26.04 LTS with Python 3.12 or later. Use a case-sensitive filesystem such as ext4 and a path with no spaces. Allow at least 40 GB of free space for sources, the toolchain and intermediate files.

```sh
sudo apt update
sudo apt install build-essential bc bison flex gawk gettext git gperf cpio curl file \
  ca-certificates diffutils patch tar \
  libelf-dev libncurses-dev libssl-dev python3 python3-dev python3-setuptools \
  rsync unzip wget zlib1g-dev zstd pahole kmod squashfs-tools \
  device-tree-compiler u-boot-tools
```

Run the build as an unprivileged user. The commit in `git checkout` pins the verified source. The `prepare` step creates the `xwrt-build` directory.

```sh
git clone --filter=blob:none --single-branch https://github.com/daniel-vald/XWRT.git
cd XWRT
git checkout --detach a6ec5c3b08a5fe54ac776a739312dd00f196f83c
work="$(dirname "$PWD")/xwrt-build"

bash xwrt/src/build-from-source.sh prepare "$work"
bash xwrt/src/build-from-source.sh compile "$work"
bash xwrt/src/build-from-source.sh finish "$work"
(cd "$work/output" && sha256sum -c SHA256SUMS)
```

The script fetches pinned build inputs and RC01 radio data, checks their SHA-256 checksums, and builds the images with OpenWrt. To limit parallel jobs, use `JOBS=4 bash xwrt/src/build-from-source.sh compile "$work"`.

The output directory `$work/output/` contains `XWRT_26.12.26_XR10000-local.bin`, `recovery.itb`, `SHA256SUMS`, the `build.pub` public key and local signing files. Keep `build.sec` private and stored separately. Local image checksums differ from the published release. Before installing your local sysupgrade, configure trust in the local public key and run `sysupgrade -T` on the target router.

Prebuilt third-party applications and radio data come from pinned archives. OpenWrt compiles the remaining image components.

## Build validation

A clean build on ARM64 Ubuntu 26.04.1 with eight vCPUs produced a 68.55 MB sysupgrade and a 28.39 MB recovery FIT. All 349 package names and the kernel ABI matched the published sysupgrade. The script checked dependencies for all 112 installed kernel modules, the signature, device model, FIT, SquashFS, and SHA-256 checksums for both images.
