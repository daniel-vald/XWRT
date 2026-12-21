# Installation and updates

[Русский](INSTALL.md) · **English**

XWRT XR10000 images are for the **Xiaomi Router 10000, BE10000 RC01**. Check the model on the case label.

## If XWRT is already installed

![Over-the-air update flow in LuCI](assets/update.en.svg)

Open **System → Backup / Flash Firmware**. Under **Online update**, choose **Check for updates**. XWRT checks the manifest signature, archive and image hashes, device model and compatibility with `sysupgrade -T`. Installation starts after you confirm.

For a manual update, extract the ZIP, check `SHA256SUMS` and select the matching `.bin` under **Flash image**. LuCI has a separate section for uploading files. It stores them in `/tmp/xwrt-uploads/`.

When keeping your settings, leave the USB extroot drive connected. The first boot prepares a new upper layer. After reboot, XWRT checks the ROM, root and USB build identifiers, USB UUID and service health. It removes the previous layer after these checks pass. If the drive is unavailable, the router boots from NAND and can resume the migration when you reconnect the same drive.

[Public release and SHA-256](../releases/XWRT_26.12.20_XR10000/README.en.md)

## First installation from MiWiFi

The RC01 kit is `XWRT_XR10000_STOCK_MIGRATION.zip`. It includes MIBIB, U-Boot, factory, three scripts and `SHA256SUMS`. The full procedure still needs hardware validation on clean NAND. Wait for that validation before replacing the stock bootloader.

The kit scripts use an existing administrative SSH session. They check the model and partition layout and back up the NAND. Web Recovery installs the factory image. Once factory is running, install compatible releases with the regular signed sysupgrade.

[Migration kit sources](../src/stock-migration) · [Archive and checksum](../releases/XWRT_26.12.20_XR10000/README.en.md)

## Diagnostic UART

On the MC01 board, the pins run `TX`, `GND`, `RX`, `VCC` starting at the white fan connector. Use 115200 8N1 and a 1.8 V signal at the board's `RX` pin. Leave `VCC` unconnected. Both console output and command input were verified in U-Boot.
