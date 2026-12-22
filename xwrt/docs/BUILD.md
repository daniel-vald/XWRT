# Сборка XWRT 26.12.22 XR10000 R18

**Русский** · [English](BUILD.en.md)

Профиль XWRT – `qualcommbe/ipq95xx`, `DEVICE_xiaomi_be10000`, AArch64 Cortex-A53, Linux 6.18.68. Пакеты используют APK и ABI ядра этой сборки.

| Что нужно | Где находится |
| --- | --- |
| Закреплённые версии OpenWrt, feeds, Linux и платы | [Исходники и лицензии](SOURCES.md) |
| DTS, интеграция PPE, ath12k и SFP | [Исходники платы](../sources/be10000), [патчи платы](../src/be10000), [серия Linux 6.18.68](../src/k6.18.68) |
| Утилиты и приложения XWRT | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [индикаторы](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI и службы](../src/be10000/product-root) |
| Конфигурации и контрольные суммы | [Конфигурация XWRT](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [входные образы](../sources/xr10000-26.12.22/base/SHA256SUMS), [бинарные приложения](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

Инструкция проверена для третьей сборки R18. Используйте [закреплённую ревизию исходников](https://github.com/daniel-vald/XWRT/tree/272ad0a436860797174b3e6bf98558d6fc121b0e) и [два архива сборочных входов в ветке build-inputs](https://github.com/daniel-vald/XWRT/tree/40521ceb0b679150d7dd8db7ec60789bb1520d30/R18).

## Полная сборка из исходников

Для полного построения Linux, toolchain, пакетов OpenWrt, NAND и RAM FIT используйте Ubuntu с файловой системой, чувствительной к регистру. Используйте Python 3.12+ и новый каталог без пробелов на диске со свободным местом для toolchain, исходников и промежуточных файлов. Установите зависимости в Ubuntu.

```sh
sudo apt update
sudo apt install build-essential bc bison flex gawk gettext git gperf cpio curl file \
  ca-certificates diffutils patch tar \
  libelf-dev libncurses-dev libssl-dev python3 python3-dev python3-setuptools \
  rsync unzip wget zlib1g-dev zstd pahole kmod squashfs-tools \
  device-tree-compiler u-boot-tools
```

Выполняйте следующие команды от обычного пользователя.

```sh
git clone --filter=blob:none --single-branch https://github.com/daniel-vald/XWRT.git
cd XWRT
git checkout --detach 272ad0a436860797174b3e6bf98558d6fc121b0e
work="$(dirname "$PWD")/xwrt-r18-build"
bash xwrt/src/k6.18.68/r18/prepare_source.sh "$work"
bash xwrt/src/k6.18.68/r18/compile_source.sh "$work"
bash xwrt/src/k6.18.68/r18/finish_source.sh "$work"
(cd "$work/output" && sha256sum -c SHA256SUMS)
```

Сценарий [`prepare_source.sh`](../src/k6.18.68/r18/prepare_source.sh) создаёт рабочее дерево и выполняет следующие этапы.

1. Загружает два архива входов R18 и официальную прошивку MiWiFi 1.1.16 для RC01. Проверяет SHA-256 архивов и извлечённых файлов.
2. Создаёт отдельное дерево OpenWrt на коммите `2e42fc0fd297ffd7290d438edd038efcb2a629d6` и записывает его ревизию в `.xwrt-openwrt-revision`.
3. Загружает закреплённые Packages и LuCI в `$work/feeds/`, записывает фактические полные хеши коммитов в `.xwrt-revision` каждого feed, собирает `po2lmo`. Подключает локальные каталоги в `feeds.conf` через `src-link`. После `./scripts/feeds update packages luci` запускает `stage_web.py "$work/openwrt"`, затем `./scripts/feeds install -a`.
4. Накладывает `kernel-6.18.patch`, выборочные общие патчи OpenWrt из `$work/inputs/openwrt-0e2b0b68295c.patch` и `ppe-conntrack.patch`. Файл `openwrt-0e2b0b68295c.patch` входит в основной ZIP входов. Исключения для общих патчей ядра закреплены в сценарии.
5. Копирует `BUILD.config` в `.config` и запускает `r10/stage.py "$work/openwrt" --from-source`. Этот режим учитывает уже подготовленные DTS, MAC-адреса, Wi-Fi и firewall4. Скрипт сам применяет `r11/pppossh-service-home.patch`. Затем `r18/stage.py "$work/openwrt"` повышает mac80211 с r82 до r83 и добавляет три патча ath12k.
6. Подключает закреплённые обновления рецептов пакетов сборки 3, заводской BDF, AdGuard Home 1.0.3, изменения LuCI и OTA. Выбирает профиль `xiaomi_be10000`, добавляет 6in4, Fail2ban и NFC в ROM и выполняет `make defconfig`.

[`compile_source.sh`](../src/k6.18.68/r18/compile_source.sh) запускает `make -j"$(nproc)" download V=s` и полную компиляцию NAND с `CONFIG_TARGET_ROOTFS_INITRAMFS=`. Затем создаёт отдельный корень recovery из вновь собранных пакетов без Fail2ban и его зависимостей Python, как в закреплённом RAM FIT R17, и вызывает `make target/linux/install CONFIG_TARGET_ROOTFS_SQUASHFS=`. Это позволяет соблюсти лимит загрузчика для несжатого RAM Image в 67,1 МБ при полном составе NAND.

[`finish_source.sh`](../src/k6.18.68/r18/finish_source.sh) берёт NAND и RAM FIT из `bin/targets/qualcommbe/ipq95xx/`, создаёт отдельную пару ключей для локальной сборки и проверяет подписанный sysupgrade. В `$work/output/` появляются `XWRT_26.12.22_XR10000-local.bin`, `recovery.itb`, `SHA256SUMS` и ключи сборки. Храните закрытый ключ отдельно. Для установки локальной сборки настройте доверие к её открытому ключу и проверьте `sysupgrade -T`.

Официальный выпуск построен на закреплённых бинарных входах R17 с обновлёнными пакетами R18. Полная компиляция заново создаёт ядро, APK и подпись образа. Контрольные суммы локальной сборки отличаются от официальных. Архив содержит несколько закреплённых сторонних бинарных приложений и данные радио. Собственный образ можно проверять без закрытого ключа сопровождающего.

23.12.2026 цепочка из чистого клона GitHub проверена в Ubuntu 26.04.1 ARM64 на восьми vCPU. Собраны NAND 66,69 МБ и recovery FIT 56,84 МБ. В NAND совпали все 335 имён пакетов и 301 полная версия, включая ABI ядра R18. Остальные 34 версии относятся к base-files и LuCI и отличаются форматом идентификаторов Git. В RAM – 323 пакета. Проверены модель, FIT, SquashFS, подпись, все зависимости kmod от ABI и SHA-256 образов. Тест выполнен в среде сборки без загрузки на роутере. Перенос двух входных ZIP в ветку build-inputs проверен из нового клона закреплённой ревизии. Их SHA-256 и содержимое совпали, подготовка дерева завершилась успешно.
