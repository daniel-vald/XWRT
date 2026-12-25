# XWRT 26.12.26 XR10000 R19

[Русский](README.md) · **English**

[Download the release](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.26_XR10000-R19) · [Installation and updates](../../docs/INSTALL.en.md)

## Changes

- Updated to Linux 6.18.71 LTS with xHCI fixes. The PPE and PCS drivers load in preinit so Ethernet is available in failsafe.
- Fixed repeated clearing of the hardware offload flag during flowtable teardown.
- Added UAS, WireGuard with `wg`, IFB for ingress traffic control, and VFAT to the standard image.
- Updated dnsmasq, Dropbear, netifd, firewall4, libelf and other system packages. Updated Mihomo to 1.19.36.

## Installing additional modules

The build's APK configuration includes its module feed. Refresh the indexes and select a package in the LuCI package manager, or install it over SSH.

```sh
apk update
apk add kmod-fs-exfat
```

The feed offers exFAT, NTFS3, ksmbd, BBR and USB networking drivers for CDC Ethernet, NCM, MBIM, QMI, RNDIS, RTL8152 and ASIX. SMB servers and modems may also require user-space packages.

Modules are tied to the released kernel ABI. During the next upgrade, XWRT preserves the names of manually installed modules. Run `xwrt-kmods list` after the upgrade to see which modules to reinstall from the new firmware's feed.

## USB diagnostics

Run `xwrt-usb-status` to see both logical xHCI ports, their link state, enumerated VID:PID pairs, link speeds, drivers and the active extroot. If a drive disappears after a reboot, run the command before reconnecting it. Keep the extroot drive attached during a firmware upgrade.

When switching from MiWiFi on RC01, use the pinned migration kit and the [installation instructions](../../docs/INSTALL.en.md). Once Factory boots, update XWRT from LuCI.
