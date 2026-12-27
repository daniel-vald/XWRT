# Исходники и лицензии

**Русский** · [English](SOURCES.en.md)

Базовое дерево и история этого репозитория взяты из OpenWrt `main`. Ревизии в таблице относятся к опубликованной сборке XWRT.

| Компонент | Источник |
| --- | --- |
| OpenWrt | [База `2e42fc0fd297`](https://github.com/openwrt/openwrt/tree/2e42fc0fd297ffd7290d438edd038efcb2a629d6) и [обновление пакетов `2d24f29baa2b`](https://github.com/openwrt/openwrt/tree/2d24f29baa2b547fe03f7d55e6374b34758cefb6) |
| OpenWrt Packages и LuCI | [Packages `5da34d372f07`](https://github.com/openwrt/packages/tree/5da34d372f07ac6e179cbc9326764be057f2091c) и [LuCI `fde109ce2468`](https://github.com/openwrt/luci/tree/fde109ce2468b20797ed672bfbc08a52a95dfd29) |
| Закреплённые рецепты обновления пакетов | [Закреплённое дерево OpenWrt](https://github.com/daniel-vald/XWRT/tree/XWRT_26.12.22_XR10000-R18-build3/package), [Packages – обновление zsh 5.9.3](https://github.com/openwrt/packages/commit/fe82ce45ca541943399ed4b622770adfb771880d). |
| Исправление TLS R18 | [Рецепт совместной пересборки](../src/k6.18.68/r18/rebuild_tls.sh) · [Закреплённые APK](https://github.com/daniel-vald/XWRT/tree/b171579859486b82dfbb027091c4d5b86a525b96/R18) · [Проверка TLS](../src/k6.18.68/r18/verify_tls.py) |
| Дополнения R19 | [OpenWrt `b1a5dd519a2a`](https://github.com/openwrt/openwrt/tree/b1a5dd519a2a62de7b2103972f7fe102ef279925), [Packages `79221314bf61`](https://github.com/openwrt/packages/tree/79221314bf618d8b267bc4b82cdf421315a2b9fc), [LuCI `39d730bd1e6a`](https://github.com/openwrt/luci/tree/39d730bd1e6a32f8503e93ae5248e7ffdb13b86c), [XWRT R19](../src/k6.18.68/r19/README.md) |
| Дополнения R20 | [OpenWrt `d364805e208b`](https://github.com/openwrt/openwrt/tree/d364805e208b9e126e0b264a9bdc4b4d131609e7), [Packages `c06882b5a133`](https://github.com/openwrt/packages/tree/c06882b5a13378bdcc62a09090716f60526c0c90), [LuCI `28ad5ea43adf`](https://github.com/openwrt/luci/tree/28ad5ea43adf49915dfa33cd6c1722421c9addfc), [XWRT R20](../src/k6.18.68/r20/README.md) |
| Linux | [6.18.71 LTS](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.18.71) |
| Интеграция платы | DTS, ath12k и backports из дерева платы `d58852d4b8dc`, правки PPE Direct Switch, SFP и ath12k из `f8dd45659dfc`. [Срез исходников платы](../sources/be10000) · [Ревизия базы платы](https://api.github.com/repositories/1432755537/commits/d58852d4b8dce5c519bf0fa8af59f6f6f14dd90e) · [Ревизия обновлений](https://api.github.com/repositories/1432755537/commits/f8dd45659dfc69ac62465cc509dd0ed116f60520) |
| Qualcomm QSDK | В правке остановки очередей EDMA зафиксированы исходные ревизии `nss-dp`, `nss-ppe` и `qca-ssdk` из `win_qsdk.common.1.0.r51`. QSDK 13 mesh использовался в ранней ветке XWRT. Для версии на OpenWrt адаптированы описание платы, данные радио и часть правок ускорения из QSDK 15. [Описание перехода на OpenWrt](https://4pda.to/forum/index.php?p=146527153&showtopic=1059931&view=findpost) · [Патч PPE](../src/k6.18.68/r10/0701-net-ppe-flush-Direct-Switch-queues-before-ring-teardown.patch) |
| Заводская микропрограмма и калибровка | На каждом RC01 калибровка и MAC отдельных радио читаются из заводского ART, код 10G PHY берётся из заводского раздела. Для QCN9274 HW2 используется микропрограмма `WLAN.WBE.1.6-01243` из linux-firmware, отдельные BDF и regdb. [Рецепт калибровки](../src/be10000/caldata.sh) · [Рецепт платы](../src/be10000/board.py) |
| Загрузчик перехода | U-Boot 2016.01, открытая база Qualcomm QSDK 12.5. [Закреплённая ревизия `72f6c8218f6a`](https://github.com/1980490718/u-boot-2016/tree/72f6c8218f6aeab6805f0467e2870550601447c4) · [Патчи RC01](../src/stock-migration/uboot) |
| Приложения | [OpenClash](https://github.com/vernesong/OpenClash), [Mihomo](https://github.com/MetaCubeX/mihomo), [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome), [ttyd](https://github.com/tsl0922/ttyd) и зависимости из feeds OpenWrt. [Версии пакетов XWRT](../releases/XWRT_26.12.26_XR10000-R20/XWRT_26.12.26_XR10000.manifest) |

Лицензия OpenWrt приведена в [COPYING](../../COPYING). Лицензии, SPDX и подписи авторов отдельных компонентов указаны рядом с исходниками. Скомпилированные образы размещаются в [GitHub Releases](https://github.com/daniel-vald/XWRT/releases).
