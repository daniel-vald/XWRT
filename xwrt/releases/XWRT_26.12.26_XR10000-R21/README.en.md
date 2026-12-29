# XWRT 26.12.26 XR10000 R21

Release for Xiaomi Router 10000 (RC01) on Linux 6.18.71 LTS.
[Русский](README.md)

- Auto WAN handles network service startup and restart while WAN status is unavailable.
- The helper dnsmasq for LuCI reverse DNS picks up the loopback address when it becomes available.
- Firewall reloads restart Fail2ban if it is already running.
- Added the arp utility for AdGuard Home. The service restores its work directory permissions at startup.
- **Network → SFP+** offers Auto, 1000BASE-X, 2500BASE-X and 10GBASE-R.
  Auto-negotiation is configurable for 1000BASE-X.
  The port restores the previous mode if it loses the link.
- The ODI DFP-34X-2C3 supports manual 2500BASE-X. Set the same host
  mode on the stick. Auto retains 1000BASE-X for this module.
- Fixed an SFP+ mode change deadlock that prevented automatic rollback
  when the link did not come up.
- Firewall starts once at boot.
- `apk update && apk upgrade` preserves firmware package versions.
  Additional packages can upgrade when their dependencies are compatible.
- Updated hostapd disconnection handling for BSS Transition Management.

[R21 source notes](../../src/firmware/r21/README.md)

Ubuntu verification covered the sysupgrade and OTA signatures,
the NAND and RAM images, and the ZIP contents.
[Checksums](SHA256SUMS)
