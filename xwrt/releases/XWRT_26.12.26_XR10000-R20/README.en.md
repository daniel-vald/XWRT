# XWRT 26.12.26 XR10000 R20

[Русский](README.md) · **English**

Release for Xiaomi Router 10000 (RC01).
[Download R20](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.26_XR10000-R20) · [Installation and updates](https://github.com/daniel-vald/XWRT/blob/main/xwrt/docs/INSTALL.en.md)

## LuCI

- The footer links to a feedback form that sends the name, e-mail, subject,
  message and `26.12.26_XR10000_feedback.zip` with selected logs via Telegram. The bot splits long reports into numbered parts.
- Overview shows the CPU, 10G Ethernet, and available Wi-Fi radio
  temperatures below CPU load.
- Use `logread` to read the system log. The `/tmp/system.log` placeholder
  in settings points to an optional temporary log file.

## NAND and packages

- The QPIC driver checks nearly erased codewords after ECC errors. When
  a read cannot be corrected, UBI diagnostics report the eraseblock and error.
- PPE falls back to software processing for unsupported PPPoE paths.
- Updated Python to 3.14.11 and refreshed BusyBox, wifi-scripts, U-Boot
  tools, and selected LuCI components. Additional kernel modules are available from the signed APK feed for this release's ABI.

## Updating from R19

Open **System → Backup / Flash Firmware** and select **Check for updates**. LuCI will offer R20 for version `26.12.26_XR10000`. Keep your USB extroot drive connected during the upgrade.

[Checksums](SHA256SUMS)
