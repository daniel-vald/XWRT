# XWRT 26.12.22 XR10000 R18

Linux 6.18.68 LTS for Xiaomi Router 10000 (BE10000 RC01). The signed sysupgrade, source archive and MiWiFi migration kit are available in [GitHub Releases](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18).

## Wi-Fi

- All three radios use the factory RC01 board data. The BDFs in MiWiFi 1.1.16 and 1.1.56 are byte-for-byte identical. The driver reads device-specific calibration from ART.
- With the previous 2.4 GHz BDF, 6 of 25 connection attempts carried traffic. The driver reported transmission failures on authentication and association responses. With the factory BDF and the same settings, all 25 attempts connected and carried traffic. WPA3 and both authentication methods on a WPA2/WPA3 transition network were checked separately.
- LuCI filters primary channels by radio, channel width and the availability of secondary channels. A 20 MHz client can connect to a 40 MHz AP. On 2.4 GHz, hostapd can narrow the AP to 20 MHz when it detects overlapping networks. Narrower clients can also connect to a 160 MHz AP. In testing, an 80 MHz client connected to an AP operating at 160 MHz.
- LuCI hides unsupported Ad-Hoc, Pseudo Ad-Hoc, distance and fragmentation controls. The country code applies to all radios. The RTS/CTS threshold applies to the selected radio. HT and VHT LDPC settings appear in the modes where they apply.

## Ethernet

- The built-in Ethernet port dialog uses the speeds and duplex modes supported by the local port. Available SFP+ speeds depend on the installed module.

## 5 GHz comparison

On the existing network with the AP operating at 160 MHz, each BDF passed 25 WPA2 and 25 WPA3 reconnections. Both delivered 900 of 900 packets in the continuous run. The client used 80 MHz. Median connection times were 0.41–0.42 seconds.

## Installation and verification

Verify the SHA-256, extract the matching `.bin` file and upload it under **System → Backup / Flash Firmware**. Leave **Keep settings** selected and keep the USB drive connected if you use extroot. Installation and migration of the USB overlay normally take two boots.

Hardware acceptance includes testing on clean NAND and a separate 2.4 GHz run with the AP operating at 40 MHz. In the current RF environment, coexistence narrowed the channel to 20 MHz. Recovery uses the verified RAM FIT from 26.12.20.

[SHA-256](SHA256SUMS) · [Package manifest](XWRT_26.12.22_XR10000.manifest) · [Build inputs](../../sources/xr10000-26.12.22/README.md).
