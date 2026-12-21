**Русский** · [English](README.en.md)

<p align="center">
  <img src="xwrt/docs/assets/xwrt.svg" alt="XWRT для Xiaomi Router 10000" width="1000">
</p>

# XWRT для Xiaomi Router 10000

Прошивка на базе **OpenWrt** для **Xiaomi BE10000 RC01**. XWRT поддерживает три радиомодуля Wi-Fi 7, проводные порты, 10GE и 10G SFP+. Назначением WAN, аппаратным ускорением, охлаждением и подсветкой можно управлять из LuCI.

[Скачать R16](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.20_XR10000-R16) · [Что изменилось](xwrt/releases/XWRT_26.12.20_XR10000/README.md) · [Исходники и сборка](xwrt/docs/BUILD.md)

| Возможность | Как работает |
| --- | --- |
| **Auto WAN / LAN** | Выбирает аплинк по ответу DHCP или PPPoE. Остальные подключённые порты входят в LAN после проверки. |
| **Аппаратное ускорение** | Qualcomm PPE и EDMA обслуживают проводные потоки. Direct Switch связывает PPE с радиомодулями QCN9274. |
| **Обновление из LuCI** | Подписанный sysupgrade вручную или через OTA. XWRT переносит настройки на USB extroot при обновлении. |
| **Настройки устройства** | NFC для подключения к Wi-Fi, вентилятор, RGB и отдельные индикаторы передней панели и портов. |

## Установка

На XWRT откройте **Система → Восстановление / Обновление**. Можно проверить обновление по сети или выбрать подписанный `.bin` из ZIP. Для первого перехода с MiWiFi используется отдельный комплект для RC01. Его приёмка на чистом NAND ещё впереди.

[Обновление, USB extroot и переход с MiWiFi](xwrt/docs/INSTALL.md)

## Подробнее

- [Сеть, Wi-Fi, драйверы и функции LuCI](xwrt/docs/FEATURES.md)
- [Ревизии исходников, сборка и проверка образа](xwrt/docs/BUILD.md)
- [Происхождение компонентов и лицензии](xwrt/docs/SOURCES.md)
- [Документация OpenWrt](https://openwrt.org/docs/start)

Сопровождающий XWRT – **DV**.
