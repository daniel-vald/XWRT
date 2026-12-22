# Сборочные входы XWRT 26.12.22 XR10000 R18

Публичный образ R17, OTA-сборка 3, задаёт FIT, ABI ядра, заводскую калибровку ART и формат записей ath12k. Три BDF берутся из MiWiFi 1.1.56 для RC01. Те же файлы побайтно совпадают в MiWiFi 1.1.16. Пять пакетов mac80211 обновляются до версии `6.18.68.7.2-r83`.

| Радио | QMI board ID | Файл MiWiFi |
| --- | ---: | --- |
| 5 ГГц, нижние каналы | 4 | `bdwlan.b0004` |
| 5 ГГц, верхние каналы | 2 | `bdwlan.b0002` |
| 2,4 ГГц | 1 | `bdwlan.b0001` |

[`SHA256SUMS`](SHA256SUMS) закрепляет обе версии MiWiFi, R17 и RAM FIT. [APK.SHA256SUMS](APK.SHA256SUMS) закрепляет пять пересобранных пакетов. Для R18 используется RAM FIT `recovery.itb` от R17. Подписанный вход R17 хранится как `r17-base.bin`. В `base/` закреплены [входы для воспроизведения базовой сборки](base/README.md). [Скрипт пересборки](../../src/k6.18.68/r18/repack.py).

Архивы для сборки опубликованы в [GitHub Releases R18](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18). [BUILD_INPUTS.SHA256](BUILD_INPUTS.SHA256) закрепляет их контрольные суммы. [Порядок загрузки входов и пересборки R18](../../docs/BUILD.md) · [English instructions](../../docs/BUILD.en.md).
