# Выпуски XWRT

**Русский** · [English](README.en.md)

**Xiaomi Router 10000 (RC01)** · Linux 6.18.68 LTS · `qualcommbe/ipq95xx`

| Файл | Размер | Назначение |
| --- | ---: | --- |
| [XWRT_26.12.20_XR10000.zip](https://github.com/daniel-vald/XWRT/releases/latest/download/XWRT_26.12.20_XR10000.zip) | 66,87 МБ | Подписанный sysupgrade для XWRT |
| [XWRT_XR10000_STOCK_MIGRATION.zip](https://github.com/daniel-vald/XWRT/releases/latest/download/XWRT_XR10000_STOCK_MIGRATION.zip) | 67,21 МБ | Комплект первого перехода с MiWiFi, аппаратная приёмка открыта |

[SHA-256](SHA256SUMS) · [Состав пакетов](XWRT_26.12.20_XR10000.manifest) · [Манифест OTA](XWRT-OTA.json) · [Подпись OTA](XWRT-OTA.json.sig)

[Скачать исходники XWRT (ZIP)](https://github.com/daniel-vald/XWRT/releases/latest/download/XWRT_26.12.20_XR10000-R17.zip)

## Изменения выпуска

- В OTA отображается список изменений на русском и английском. После подтверждения установки LuCI ожидает перезагрузку и открывает главную страницу.

- В LuCI **Обновление по сети** использует публичные GitHub Releases. Загрузка пользовательских файлов в `/tmp` вынесена в отдельный блок. Когда установлена текущая ревизия, LuCI сообщает об этом.
- USB extroot переносится с уточнённой сверкой UUID и идентификаторов. Проверены сохранение конфигурации, восстановление переноса и отказ при нескольких подходящих разделах.
- Auto WAN восстанавливает аплинк после потери линка. `firewall4` обновляет flowtable при появлении и исчезновении портов и клиентов WDS.
- В PPE Direct Switch исправлены порядок остановки EDMA и привязка колец к PCIe. `ath12k` обновлён до 7.2-r82. Для SFP обновлены quirks, обработка смены скорости и тайм-аут RollBall.
- Добавлены PPPoSSH с русским интерфейсом и модули Netfilter для zapret2. Для Passwall2 и его зависимостей включены модули nft socket, nf socket, inet diag и netlink diag.
- Переработана страница индикаторов, включая мобильную раскладку и раскрытие всех режимов netdev. Исправлено обновление меню LuCI.
- Обновлены APK, hostapd, ucode и libuclient. В netifd исправлена загрузка обработчиков. Для Wi-Fi сохранена привязка MAC к заводской калибровке ART каждого радио.

## Проверки

Сверены модель, FIT, SquashFS, подпись, SHA-256, ABI модулей и проверка совместимости `sysupgrade -T`. Также проверены OTA и перенос USB extroot на рабочем роутере. Для первого перехода с MiWiFi на чистом NAND требуется отдельная приёмка.

[Установка](../../docs/INSTALL.md) · [Возможности XWRT](../../docs/FEATURES.md)
