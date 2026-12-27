# Sources and licenses

[Русский](SOURCES.md) · **English**

The base tree and Git history come from OpenWrt `main`. The revisions below describe the published XWRT build.

| Component | Origin |
| --- | --- |
| OpenWrt | [Base `2e42fc0fd297`](https://github.com/openwrt/openwrt/tree/2e42fc0fd297ffd7290d438edd038efcb2a629d6) and [package updates `2d24f29baa2b`](https://github.com/openwrt/openwrt/tree/2d24f29baa2b547fe03f7d55e6374b34758cefb6) |
| OpenWrt Packages and LuCI | [Packages `5da34d372f07`](https://github.com/openwrt/packages/tree/5da34d372f07ac6e179cbc9326764be057f2091c) and [LuCI `fde109ce2468`](https://github.com/openwrt/luci/tree/fde109ce2468b20797ed672bfbc08a52a95dfd29) |
| Pinned package update recipes | [Pinned OpenWrt tree](https://github.com/daniel-vald/XWRT/tree/XWRT_26.12.22_XR10000-R18-build3/package), [Packages – zsh 5.9.3 update](https://github.com/openwrt/packages/commit/fe82ce45ca541943399ed4b622770adfb771880d). |
| R18 TLS fix | [Coordinated rebuild](../src/k6.18.68/r18/rebuild_tls.sh) · [Pinned APKs](https://github.com/daniel-vald/XWRT/tree/b171579859486b82dfbb027091c4d5b86a525b96/R18) · [TLS verification](../src/k6.18.68/r18/verify_tls.py) |
| R19 updates | [OpenWrt `b1a5dd519a2a`](https://github.com/openwrt/openwrt/tree/b1a5dd519a2a62de7b2103972f7fe102ef279925), [Packages `79221314bf61`](https://github.com/openwrt/packages/tree/79221314bf618d8b267bc4b82cdf421315a2b9fc), [LuCI `39d730bd1e6a`](https://github.com/openwrt/luci/tree/39d730bd1e6a32f8503e93ae5248e7ffdb13b86c), [XWRT R19](../src/k6.18.68/r19/README.md) |
| R20 updates | [OpenWrt `d364805e208b`](https://github.com/openwrt/openwrt/tree/d364805e208b9e126e0b264a9bdc4b4d131609e7), [Packages `c06882b5a133`](https://github.com/openwrt/packages/tree/c06882b5a13378bdcc62a09090716f60526c0c90), [LuCI `28ad5ea43adf`](https://github.com/openwrt/luci/tree/28ad5ea43adf49915dfa33cd6c1722421c9addfc), [XWRT R20](../src/k6.18.68/r20/README.md) |
| Linux | [6.18.71 LTS](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.18.71) |
| Board integration | DTS, ath12k and backports from board revision `d58852d4b8dc`, with PPE Direct Switch, SFP and ath12k updates from `f8dd45659dfc`. [Board source snapshot](../sources/be10000) · [Board revision](https://api.github.com/repositories/1432755537/commits/d58852d4b8dce5c519bf0fa8af59f6f6f14dd90e) · [Update revision](https://api.github.com/repositories/1432755537/commits/f8dd45659dfc69ac62465cc509dd0ed116f60520) |
| Qualcomm QSDK | Early XWRT builds used QSDK 13 mesh. The OpenWrt port adapts the board description, radio data and parts of the hardware acceleration code from QSDK 15. The EDMA queue teardown patch records the `nss-dp`, `nss-ppe` and `qca-ssdk` revisions from `win_qsdk.common.1.0.r51`. [OpenWrt migration notes](https://4pda.to/forum/index.php?p=146527153&showtopic=1059931&view=findpost) · [PPE patch](../src/k6.18.68/r10/0701-net-ppe-flush-Direct-Switch-queues-before-ring-teardown.patch) |
| Factory data and firmware | XWRT reads radio calibration and MAC addresses from each RC01's factory ART and loads the 10G PHY firmware from its factory partition. QCN9274 HW2 uses `WLAN.WBE.1.6-01243` from linux-firmware, with board-specific BDF and regdb files. [Calibration script](../src/be10000/caldata.sh) · [Board setup](../src/be10000/board.py) |
| Migration bootloader | U-Boot 2016.01 from the open Qualcomm QSDK 12.5 sources. [Pinned revision `72f6c8218f6a`](https://github.com/1980490718/u-boot-2016/tree/72f6c8218f6aeab6805f0467e2870550601447c4) · [RC01 patches](../src/stock-migration/uboot) |
| Applications | [OpenClash](https://github.com/vernesong/OpenClash), [Mihomo](https://github.com/MetaCubeX/mihomo), [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome), [ttyd](https://github.com/tsl0922/ttyd) and dependencies from OpenWrt feeds. [XWRT package versions](../releases/XWRT_26.12.26_XR10000-R20/XWRT_26.12.26_XR10000.manifest) |

See [COPYING](../../COPYING) for the OpenWrt license. Component licenses, SPDX identifiers and author notices accompany their sources. Compiled images are available through [GitHub Releases](https://github.com/daniel-vald/XWRT/releases).
