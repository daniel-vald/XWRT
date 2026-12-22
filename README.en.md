[Русский](README.md) · **English**

<p align="center">
  <img src="xwrt/docs/assets/xwrt.en.svg" alt="XWRT for Xiaomi Router 10000" width="1000">
</p>

# XWRT for Xiaomi Router 10000

**OpenWrt** firmware for the **Xiaomi Router 10000 (RC01)**. XWRT supports all three Wi-Fi 7 radios, the wired ports, 10GE and 10G SFP+. LuCI lets you configure WAN assignment, hardware acceleration, cooling and lighting.

R18 build 3 fixes USB extroot cleanup and updates AdGuard Home to 1.0.3.

[Download](https://github.com/daniel-vald/XWRT/releases/latest) · [Release notes](xwrt/releases/XWRT_26.12.22_XR10000/README.en.md) · [Sources and build](xwrt/docs/BUILD.en.md)

For your own build, fetch the [R18 build 3 sources](https://github.com/daniel-vald/XWRT/tree/XWRT_26.12.22_XR10000-R18-build3), the [base build inputs](https://github.com/daniel-vald/XWRT/releases/download/XWRT_26.12.22_XR10000-R18/XWRT_26.12.22_XR10000-R18-build-inputs.zip) and the [build 3 inputs](https://github.com/daniel-vald/XWRT/releases/download/XWRT_26.12.22_XR10000-R18/XWRT_26.12.22_XR10000-R18-build3-inputs.zip). Follow the [`xwrt/inputs/` setup and SHA-256 instructions](xwrt/docs/BUILD.en.md#downloading-the-build-inputs).

| Feature | How it works |
| --- | --- |
| **Auto WAN / LAN** | Chooses an uplink from a DHCP or PPPoE reply. Other connected ports join the LAN bridge after probing. |
| **Hardware acceleration** | Qualcomm PPE and EDMA handle wired traffic. Direct Switch connects PPE to the QCN9274 radios. |
| **Updates in LuCI** | Install signed sysupgrade images manually or over the air. XWRT migrates settings on USB extroot during an update. |
| **Device controls** | Join Wi-Fi via NFC and configure cooling, RGB, front-panel lights and port indicators. |

## Installation

On XWRT, open **System → Backup / Flash Firmware**. Check for an update or choose the signed `.bin` from the ZIP file. First-time installation from MiWiFi uses a separate RC01 kit.

[Updates, USB extroot and migration from MiWiFi](xwrt/docs/INSTALL.en.md)

## Documentation

- [Networking, Wi-Fi, drivers and LuCI](xwrt/docs/FEATURES.en.md)
- [Pinned sources, building and verifying images](xwrt/docs/BUILD.en.md)
- [Component origins and licenses](xwrt/docs/SOURCES.en.md)
- [OpenWrt documentation](https://openwrt.org/docs/start)
