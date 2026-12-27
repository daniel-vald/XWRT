# XWRT 26.12.26 XR10000 R20

[Русский](README.md) · **English**

Release for Xiaomi Router 10000 (RC01).
[Download R20](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.26_XR10000-R20) · [Installation and updates](https://github.com/daniel-vald/XWRT/blob/main/xwrt/docs/INSTALL.en.md)

## LuCI and feedback
- The **Write to the developer** link at the bottom of the LuCI page opens a feedback form. Enter your name, an email address for replies, a subject and your message. Your message and a ZIP archive of the logs you select will be sent to the developer on Telegram. The default subject is `XWRT 26.12.26 XR10000 R20`. We recommend keeping your message to 500 characters or fewer.
- In **Status → Overview**, the row below CPU load shows temperature readings for the CPU, Ethernet and Wi-Fi radios with available sensors.
- Online updates allow up to an hour for downloads. After a failure, the router removes temporary files and LuCI offers **Retry**.

## NAND, networking and packages
- After an ECC error, the Qualcomm QPIC driver checks for nearly erased areas of NAND. If the error cannot be corrected, UBI logs the block number and the cause of the failure.
- The router handles PPPoE traffic in software when PPE cannot accelerate the connection.
- Updated Python to 3.14.11, along with BusyBox, wifi-scripts, rpcd-mod-luci and U-Boot tools.
- Additional kernel modules for R20 are available from the signed APK repository.

[Checksums](SHA256SUMS)
