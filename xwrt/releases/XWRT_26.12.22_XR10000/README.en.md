# XWRT 26.12.22 XR10000 R18, build 3

Build 3 candidate for Xiaomi Router 10000 (BE10000 RC01) on Linux 6.18.68 LTS. The OTA client accepted the offer from build 2 and `sysupgrade -T` accepted the image on the working router. Boot and clean NAND acceptance are pending. [R18 build 2](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18).

## Changes in build 3

- Fixed USB extroot rollback cleanup after an upgrade with OpenClash disabled in LuCI. XWRT records the OpenClash setting during migration and respects its UCI override. If an enabled service fails to start, XWRT keeps the previous overlay and logs the reason.
- Review overlays from earlier upgrades against the active data and a backup. Automatic cleanup validates the overlay saved by the current upgrade.
- Updated AdGuard Home to [1.0.3](https://github.com/AdguardTeam/AdGuardHome/releases/tag/v1.0.3), zsh to 5.9.3, and the CA bundle, libelf, OpenSSL, PCRE2 and libustream-mbedTLS.

## Wi-Fi

- The `board-2.bin` container uses three BDFs from MiWiFi RC01. `bdwlan.b0001` (board ID 1, 63,488 bytes) corresponds to 2.4 GHz. `bdwlan.b0004` (ID 4) and `bdwlan.b0002` (ID 2) correspond to the lower and upper 5 GHz bands, each 100,352 bytes. The driver reads device-specific calibration from ART.
- With the previous 2.4 GHz BDF, 6 of 25 connection attempts carried traffic. The driver reported status 3 in `WMI_MGMT_TX_COMPLETION_EVENTID` for Authentication Response and Association Response frames. Sixteen attempts timed out after 15 seconds and three completed associations with total packet loss. With the factory BDF and the same settings, all 25 attempts connected and carried traffic. WPA3 and both authentication methods on a WPA2/WPA3 transition network were checked separately.
- LuCI filters primary channels by radio, channel width and the availability of secondary channels. A 20 MHz client can connect to a 40 MHz AP. On 2.4 GHz, hostapd can narrow the AP to 20 MHz when it detects overlapping networks. Narrower clients can also connect to a 160 MHz AP. In testing, an 80 MHz client connected to an AP operating at 160 MHz.
- LuCI hides unsupported Ad-Hoc, Pseudo Ad-Hoc, distance and fragmentation controls. The country code applies to all radios. Transmit power is applied through nl80211 to the interfaces of the selected radio. The RTS/CTS threshold applies to the selected radio. HT and VHT LDPC settings appear in the modes where they apply.

- ath12k `7.2-r83` includes [RX refill timer cancellation before CE cleanup](https://github.com/zh8416/immortalwrt/commit/f2b00eee0a89), [vdev statistics ID release](https://github.com/zh8416/immortalwrt/commit/0fe0c978b4ed) and [QCN9274 AP vdev stop before multi-AP channel switching](https://github.com/zh8416/immortalwrt/commit/4b2c5b887a23).

## Ethernet and LEDs

- The built-in Ethernet port dialog uses the speeds and duplex modes supported by the local port. Available SFP+ speeds depend on the installed module. Advanced LED modes are filtered by the selected network device.

## 5 GHz comparison

On the existing network with the AP operating at 160 MHz, each BDF passed 25 WPA2 and 25 WPA3 reconnections. Both delivered 900 of 900 packets in the continuous run. The client used 80 MHz. Median connection times were 0.41–0.42 seconds.

## Installation and verification

After publication, build 3 will be offered to R18 users through the LuCI update check. Use the build 3 ZIP for manual installation.

Verify the SHA-256, extract the matching `.bin` file and upload it under **System → Backup / Flash Firmware**. Leave **Keep settings** selected and keep the USB drive connected if you use extroot. Installation and migration of the USB overlay normally take two boots.

Recovery uses the RAM FIT from 26.12.20.

[SHA-256](SHA256SUMS) · [Package manifest](XWRT_26.12.22_XR10000.manifest) · [Build inputs](../../sources/xr10000-26.12.22/README.md).
