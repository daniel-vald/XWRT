# XWRT releases

[Русский](README.md) · **English**

**Xiaomi Router 10000 (RC01)** · Linux 6.18.68 LTS · `qualcommbe/ipq95xx`

| File | Size | Use |
| --- | ---: | --- |
| [XWRT_26.12.20_XR10000.zip](https://github.com/daniel-vald/XWRT/releases/latest/download/XWRT_26.12.20_XR10000.zip) | 66.87 MB | Signed sysupgrade for an existing XWRT installation |
| [XWRT_XR10000_STOCK_MIGRATION.zip](https://github.com/daniel-vald/XWRT/releases/latest/download/XWRT_XR10000_STOCK_MIGRATION.zip) | 67.21 MB | First-time migration from MiWiFi, pending hardware validation |

[SHA-256](SHA256SUMS) · [Package manifest](XWRT_26.12.20_XR10000.manifest) · [OTA manifest](XWRT-OTA.json) · [OTA signature](XWRT-OTA.json.sig)

[Download XWRT source code (ZIP)](https://github.com/daniel-vald/XWRT/releases/latest/download/XWRT_26.12.20_XR10000-R17.zip)

## Changes

- OTA displays release changes in Russian or English. After installation is confirmed, LuCI waits for the reboot and opens the home page.

- LuCI **Over-the-air update** uses public GitHub Releases. File uploads to `/tmp` are in a separate section. LuCI reports when the installed revision is current.
- USB extroot migration checks the UUID and build identifiers. Tests covered settings retention, migration recovery and refusal to continue when more than one partition matches.
- Auto WAN recovers the uplink after a link drop. `firewall4` updates the flowtable as ports and WDS clients appear or disappear.
- PPE Direct Switch fixes EDMA teardown order and pins rings to PCIe slots. `ath12k` is updated to 7.2-r82. SFP updates cover module quirks, host rate changes and the RollBall timeout.
- Adds PPPoSSH with Russian localization and Netfilter queue modules for zapret2. The image includes nft socket, nf socket, inet diag and netlink diag modules for Passwall2 and its dependencies.
- The indicator page has a new narrow-screen layout and displays all netdev modes without clipping. LuCI now refreshes its menu on page load.
- Updates APK, hostapd, ucode and libuclient. netifd fixes protocol handler loading. Each Wi-Fi radio uses the MAC from its own factory ART record.

## Verification

The public image passed checks for device model, FIT, SquashFS, signature, SHA-256, module ABI and `sysupgrade -T`. OTA and USB extroot migration were also verified on a working router. First-time migration from MiWiFi on clean NAND requires separate hardware validation.

[Installation](../../docs/INSTALL.en.md) · [XWRT features](../../docs/FEATURES.en.md)
