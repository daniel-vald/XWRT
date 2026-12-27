# XWRT features

[Русский](FEATURES.md) · **English**

XWRT runs OpenWrt with Linux 6.18.71 LTS. The `qualcommbe/ipq95xx` profile targets the Xiaomi Router 10000 (RC01). First boot sets the hostname to `XWRT`.

## Wired networking

![BE10000 ports and their OpenWrt device names](assets/ports.en.svg)

Chassis ports 1–4 map to `wan`, `lan2`, `lan3` and `lan4`. Port 5 (10GE) is `lan10g`, and port 6 (10G SFP+) is `sfp`.

**Auto WAN / LAN** probes connected ports outside `br-lan` using DHCP or PPPoE. A DHCPOFFER or PADO identifies the uplink. When several ports reply, LuCI reports the ambiguity. If the link drops, the previous uplink stays outside the LAN bridge while XWRT looks for an uplink. A newly selected WAN port adopts the original WAN MAC, and the Internet indicator follows its link. A port gets its own MAC back when it rejoins the LAN.

For a static WAN address or a VLAN uplink, select the port in **Network → Interfaces → WAN**. Firmware updates preserve existing VLANs and custom bridges. The WAN port field and the port overview in LuCI show the current assignment and link state.

**Qualcomm PPE / EDMA** provides hardware IPv4 and IPv6 flow offload. `firewall4` updates the flowtable when wired or Wi-Fi/WDS interfaces change, including multiline events containing `DEVTYPE=wlan`. The network patches integrate PPE with DSA, bridge, PPPoE, VLAN, conntrack and nftables.

**PHY and SFP+.** The board uses QCA8084 and Aquantia PHYs. The AHB, CNOC AHB and MDIO AHB clocks stay enabled for early switch access. SFP fixes cover rate detection after loss of signal and the RollBall MDIO timeout. There are module-specific quirks for the TP-Link SM410U and Zyxel PMG3000-D20B.

## Wi-Fi and NFC

- Three PCIe **Qualcomm QCN9274** radios use `ath12k` and the board's BDF. Each radio gets its MAC from its own factory ART calibration record. Support for ESMT F50D2G41KA NAND provides access to those records and to the factory firmware for the 10G PHY.
- **Wi-Fi 7 and Direct Switch.** XWRT uses the `ath12k` 7.2-r83 series. The driver binds Direct Switch rings to physical PCIe slots and drains queues before stopping EDMA. Fixes cover radio memory allocation, deferred QMI Host Capability, REO queue lifetime during cache flush, four-address clients and radio group teardown.
- **Clean XWRT installation.** `XWRT 2.4 GHz` uses channel 1 at 40 MHz and `XWRT 5.2 GHz` uses channel 36 at 160 MHz. The third access point starts disabled. Both active networks use WPA2/WPA3 Personal and the initial password `XWRT1234`. Set your password and regulatory region under **Network → Wireless**. Updates with settings retained keep your existing Wi-Fi configuration.
- **Network → NFC.** The built-in tag shares credentials for one network with WSC-capable devices. The service updates the tag when that network's settings change. NFC is off by default. Turning it off clears the tag.

## LuCI and services

| Area | Features |
| --- | --- |
| **Interfaces** | PPP over SSH with host key verification. The `ppp` user gets temporary files that are cleaned up when the interface stops. Includes 6in4 (RFC 4213), 6rd, DS-Lite and MAP. Configure 6in4 tunnels manually. |
| **Acceleration** | Hardware flowtable controls, software and hardware offload counters, and CAKE queue management. The image includes nft socket, nf socket, inet diag and netlink diag modules for compatible packages, plus Netfilter queues for zapret2. |
| **Fan and RGB** | Automatic and manual cooling through the EMC2301 and EMC2305 family driver. The controller handles spin-up, temperature and RPM. RGB uses the kernel LED class and PWM. |
| **Indicators** | Master control, separate front-panel and port groups, and advanced netdev triggers. The layout adapts to narrow screens. |
| **Applications** | AdGuard Home, OpenClash with Mihomo, DDNS, Fail2ban, UPnP IGD, NAT-PMP and PCP. The image includes PPPoE Server, PPPoE Relay, L2TP and FTPS. Local dashboards open in separate tabs. |
| **Terminal and packages** | ttyd runs inside an authenticated LuCI session with a separate system login. zsh has history and suggestions, and ash tracks its own history. Dropbear supports Ed25519 and SFTP through openssh-sftp-server. Packages use APK and signed OpenWrt feeds. |
| **Interface** | XWRT branding on Bootstrap, additional Russian translations, a port overview and client names. LuCI reloads its menu on page load. Fixes close unused ubus connections and monitor rpcd health. |
| **Temperature** | Status → Overview shows CPU, Ethernet and available Wi-Fi temperature readings below CPU load. |
| **Feedback** | The **Write to the developer** link at the bottom of the LuCI page opens a feedback form. Enter your name, an email address for replies, a subject and your message. Your message and a ZIP archive of the logs you select will be sent to the developer on Telegram. We recommend keeping your message to 500 characters or fewer. |

### Feedback privacy

The router collects and filters the selected logs. When you select Send, your browser sends them with your name, email, subject and message to a Cloudflare Worker over HTTPS. The Worker verifies the request through Cloudflare Turnstile and forwards the report to the developer on Telegram. [Cloudflare Turnstile Privacy Addendum](https://www.cloudflare.com/turnstile-privacy-policy/).

## Boot and updates

- **NAND and UBI.** Identical `ubi.mtd` parameters no longer attach the same partition twice. The initramfs XZ settings were corrected. QPIC checks nearly erased codewords after ECC errors. Sysupgrade verifies the device model, image and signature.
- **USB 3.0 and extroot.** A new firmware creates a fresh upper layer, migrates settings and keeps the previous layer until boot verification succeeds. The migration can recover the UUID mapping from saved configuration.
- **MiWiFi.** The RC01 kit has its own MIBIB, U-Boot and factory image. U-Boot Web Recovery verifies the factory SHA-256 and checks the partition layout before writing.

[Installation and updates](INSTALL.en.md) · [Code and firmware origins](SOURCES.en.md)
