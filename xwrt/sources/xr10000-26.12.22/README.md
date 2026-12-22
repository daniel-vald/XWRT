# Сборочные входы XWRT 26.12.22 XR10000 R18

Публичный образ R17, OTA-сборка 3, задаёт FIT, ABI ядра, заводскую калибровку ART и формат записей ath12k. Три BDF берутся из MiWiFi 1.1.56 для RC01. Те же файлы побайтно совпадают в MiWiFi 1.1.16. Пять пакетов mac80211 обновляются до версии `6.18.68.7.2-r83`.

| Радио | QMI board ID | Файл MiWiFi |
| --- | ---: | --- |
| 5 ГГц, нижние каналы | 4 | `bdwlan.b0004` |
| 5 ГГц, верхние каналы | 2 | `bdwlan.b0002` |
| 2,4 ГГц | 1 | `bdwlan.b0001` |

[`SHA256SUMS`](SHA256SUMS) закрепляет обе версии MiWiFi, R17 и RAM FIT. [APK.SHA256SUMS](APK.SHA256SUMS) закрепляет пять пересобранных пакетов. Для R18 используется RAM FIT `recovery.itb` от R17. Подписанный вход R17 хранится как `r17-base.bin`. В `base/` закреплены [входы для воспроизведения базовой сборки](base/README.md). [Скрипт пересборки](../../src/k6.18.68/r18/repack.py).

Сборочные архивы опубликованы в [GitHub Releases R18](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18). [BUILD_INPUTS.SHA256](BUILD_INPUTS.SHA256) закрепляет архивы для подготовки платы, пересборки и восстановления базового дерева. Инструкция для внешних сборщиков включает загрузку подписанного R17 и официального MiWiFi 1.1.16, подготовку `xwrt/inputs/` и проверку результата. [Сборка из клона GitHub](https://github.com/daniel-vald/XWRT/blob/main/xwrt/docs/BUILD.md).

Для сборки 3 к исходным входам R18 добавлен архив
`XWRT_26.12.22_XR10000-R18-build3-inputs.zip` с AdGuard Home 1.0.3
для Linux ARM64 и шестью APK из подписанных индексов OpenWrt
AArch64 Cortex-A53. В архиве есть `SHA256SUMS` для каждого файла.
[Вложения на странице R18](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18) · [Контрольная сумма архива](../../releases/XWRT_26.12.22_XR10000/SHA256SUMS).
