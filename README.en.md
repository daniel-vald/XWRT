[Русский](README.md) · **English**

<p align="center">
  <img src="xwrt/docs/assets/xwrt.en.svg" alt="XWRT for Xiaomi Router 10000" width="1000">
</p>

# XWRT for Xiaomi Router 10000

**OpenWrt** firmware for the **Xiaomi Router 10000 (RC01)**. XWRT supports all three Wi-Fi 7 radios, the wired ports, 10GE and 10G SFP+. LuCI lets you configure WAN assignment, hardware acceleration, cooling and lighting. It runs Linux 6.18.71 LTS.

[Download latest release](https://github.com/daniel-vald/XWRT/releases/latest) · [Release notes](xwrt/releases/XWRT_26.12.26_XR10000-R20/README.en.md) · [Sources and build](xwrt/docs/BUILD.en.md)

| Feature | How it works |
| --- | --- |
| **Auto WAN / LAN** | Chooses an uplink from a DHCP or PPPoE reply. Other connected ports join the LAN bridge after probing. |
| **Hardware acceleration** | Qualcomm PPE and EDMA handle wired traffic. Direct Switch connects PPE to the QCN9274 radios. |
| **Wi-Fi 7** | Three QCN9274 radios use factory BDF profiles and ART calibration. LuCI controls the channel, width and transmit power per radio. |
| **Updates in LuCI** | Install signed sysupgrade images manually or over the air. LuCI shows release changes in Russian or English and asks for confirmation before installing. |
| **USB extroot and recovery** | XWRT migrates settings on USB and keeps the backup overlay until the new system boots successfully. A separate RC01 kit is available for migration from MiWiFi. |
| **Device controls** | Join Wi-Fi via NFC and configure cooling, RGB, front-panel lights and port indicators. Ethernet speed and duplex settings are available. |
| **Overview and diagnostics** | Shows CPU, Ethernet and available Wi-Fi temperatures. Run `xwrt-usb-status` to inspect USB ports and extroot. LuCI can also upload files to a temporary directory. |
| **Feedback** | Use the link at the bottom of the LuCI page to contact the developer’s Telegram group. You can download the ZIP and review the selected logs before sending. |
| **Packages and services** | Includes AdGuard Home, OpenClash with Mihomo, DDNS and Fail2ban. Includes WireGuard and USB UAS. A signed APK feed provides exFAT, NTFS3, BBR and USB networking drivers. |

## Installation

On XWRT, open **System → Backup / Flash Firmware**. Choose **Check for updates** for OTA, or select the signed `.bin` from the ZIP file for a manual update. First-time installation from MiWiFi uses a separate RC01 kit.

[Updates, USB extroot and migration from MiWiFi](xwrt/docs/INSTALL.en.md)

## Documentation

- [Networking, Wi-Fi, drivers and LuCI](xwrt/docs/FEATURES.en.md)
- [Component origins and licenses](xwrt/docs/SOURCES.en.md)
- [XWRT release history](https://github.com/daniel-vald/XWRT/releases)
- [OpenWrt documentation](https://openwrt.org/docs/start)
