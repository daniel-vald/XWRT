# Installation and updates

[Русский](INSTALL.md) · **English**

XWRT XR10000 images are for the **Xiaomi Router 10000 (RC01)**. Check the model on the case label.

## If XWRT is already installed

![Over-the-air update flow in LuCI](assets/update.en.svg)

Open **System → Backup / Flash Firmware**. Under **Online update**, choose **Check for updates**. XWRT retrieves the manifest from [Latest on GitHub](https://github.com/daniel-vald/XWRT/releases/latest) and checks its signature, archive and image hashes, device model and compatibility with `sysupgrade -T`. Available updates display the release changes in Russian or English. After confirming installation, LuCI waits for the reboot and opens the home page.

You can upgrade from R19 to R20 over the air and keep your settings. Both use version `26.12.26_XR10000`. The signed manifest identifies the revision.

If the download times out after 10 minutes on R19, download the ZIP on your computer, verify the SHA-256 checksum and select the extracted `.bin` in LuCI. R20 allows up to one hour for downloads. If a download fails, click **Retry**.

For a manual update, extract the ZIP, check `SHA256SUMS` and select the matching `.bin` under **Flash image**. LuCI has a separate section for uploading files. It stores them in `/tmp/xwrt-uploads/`.

When keeping your settings, leave the USB extroot drive connected. The first boot prepares a new upper layer. After reboot, XWRT checks the ROM, root and USB build identifiers, USB UUID and service health. It removes the previous layer after these checks pass. If the drive is unavailable, the router boots from NAND and can resume the migration when you reconnect the same drive.

Earlier R18 builds can upgrade directly to the latest build over OTA with the same version `26.12.22_XR10000`. The current build fixes TLS verification in APK and uclient-fetch and retains the rollback overlay cleanup fix for systems with OpenClash disabled in LuCI. Review overlays left by earlier upgrades separately.

[Public release and SHA-256](../releases/XWRT_26.12.26_XR10000-R20/README.en.md)

## First installation from MiWiFi

The RC01 kit is `XWRT_XR10000_STOCK_MIGRATION.zip`. It includes MIBIB, U-Boot, factory, three scripts and `SHA256SUMS`.

The kit scripts use an existing administrative SSH session. They check the model and partition layout and back up the NAND. Web Recovery installs the factory image. Once factory is running, install compatible releases with the regular signed sysupgrade.

[Migration kit sources](../src/stock-migration) · [Archive and checksum](../releases/XWRT_26.12.26_XR10000-R20/README.en.md)

## Diagnostic UART

On the MC01 board, the pins run `TX`, `GND`, `RX`, `VCC` starting at the white fan connector. Use 115200 8N1 and a 1.8 V signal at the board's `RX` pin. Leave `VCC` unconnected. Both console output and command input were verified in U-Boot.
