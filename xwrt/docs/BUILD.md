# Сборка XWRT XR10000

**Русский** · [English](BUILD.en.md)

Профиль XWRT – `qualcommbe/ipq95xx`, `DEVICE_xiaomi_be10000`, AArch64 Cortex-A53, Linux 6.18.68. Пакеты используют APK и ABI ядра этой сборки.

| Что нужно | Где находится |
| --- | --- |
| Закреплённые версии OpenWrt, feeds, Linux и платы | [Исходники и лицензии](SOURCES.md) |
| DTS, интеграция PPE, ath12k и SFP | [Исходники платы](../sources/be10000), [патчи платы](../src/be10000), [серия Linux 6.18.68](../src/k6.18.68) |
| Утилиты и приложения XWRT | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [индикаторы](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI и службы](../src/be10000/product-root) |
| Конфигурации и контрольные суммы | [Конфигурация XWRT](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [входные образы](../sources/xr10000-26.12.22/base/SHA256SUMS), [бинарные приложения](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

## Подготовка дерева платы

Используйте Linux с файловой системой, чувствительной к регистру, и [инструменты сборки OpenWrt](https://openwrt.org/docs/guide-developer/build-system/install-buildsystem). Рецепты этого выпуска привязаны к зафиксированному коммиту `main`.

```sh
repo=$(git rev-parse --show-toplevel)
build=$(mktemp -d /tmp/xwrt-build.XXXXXX)
inputs="$repo/xwrt/inputs"
board="$repo/xwrt/sources/be10000"
src="$repo/xwrt/src"
git worktree add --detach "$build" 2e42fc0fd297ffd7290d438edd038efcb2a629d6
git -C "$build" rev-parse HEAD > "$build/.xwrt-openwrt-revision"
python3 "$src/be10000/board.py" "$build" "$board" "$inputs/board-xiaomi_be10000.qcn9274"
python3 "$src/be10000/stage_offload.py" "$build" "$board" "$inputs/qcn9274-regdb.bin"
```

Входы `board-xiaomi_be10000.qcn9274` и `qcn9274-regdb.bin` соответствуют `board-2.bin` и `regdb.bin` из каталога `lib/firmware/ath12k/QCN9274/hw2.0/` публичного образа XWRT. Скрипты сверяют SHA-256 обоих входов перед применением. После подготовки к сборке проверьте, что `git -C "$build" diff` соответствует профилю RC01.

## Состав сборки XWRT

1. Подключите закреплённые feeds Packages и LuCI. Скрипт [stage_web.py](../src/be10000/stage_web.py) добавляет перевод, оформление и изменения LuCI, в том числе закрытие сеансов ubus. Скрипт [stage_home.py](../src/be10000/stage_home.py) готовит общие пакеты XWRT и обновляет загрузчик extroot. Для него нужны приложения из `inputs.sha256` и `APPLICATIONS.SHA256`. Перед подготовкой OpenClash соберите его `openclash.ru.lmo` командой `po2lmo openclash.ru.po openclash.ru.lmo` из [каталога перевода](../src/home-luci), выходной файл поместите в `root/usr/lib/lua/luci/i18n/` этого каталога.
2. Примените [kernel-6.18.patch](../src/k6.18.68/kernel-6.18.patch), общие патчи `target/linux/generic/*` из [OpenWrt `0e2b0b68295c`](https://github.com/openwrt/openwrt/commit/0e2b0b68295c89e074ef93cc438fcb95c4ca6b98) кроме `kernel-6.18` и `hack-6.18/904-debloat_dma_buf.patch`, затем [ppe-conntrack.patch](../src/k6.18.68/ppe-conntrack.patch).
3. После установки feeds подготовьте обновление пакетов через [r10/stage.py](../src/k6.18.68/r10/stage.py), примените [BUILD.config](../sources/xr10000-26.12.22/base/BUILD.config), затем выполните `make defconfig`, `make download` и `make`. В подготовленном дереве R9 часть изменений общих пакетов и LuCI уже присутствует. Скрипт подготовки проверяет ожидаемую разметку файлов и останавливается при расхождении.
4. XWRT пересобирается из закреплённых публичных входных образов. [repack.py](../src/k6.18.68/r10/repack.py) использует публичный R9, RAM FIT R9 и APK с нужным ABI. [build_fit.sh](../src/k6.18.68/r10/build_fit.sh) готовит NAND и RAM FIT. Затем [sign_rootfs.py](../src/be10000/sign_rootfs.py) оформляет sysupgrade и [verify_artifacts.py](../src/be10000/verify_artifacts.py) проверяет модель, FIT, SquashFS и состав файлов.

При сборке для публичного OTA передайте одинаковый номер ревизии в `--ota-revision` и номер сборки в `--ota-build` при вызове `repack.py` и `sign_rootfs.py`. При повторном выпуске той же ревизии увеличьте номер сборки. Передайте `--changes changes.json` при создании [подписанного манифеста](../src/be10000/ota/make_manifest.py). В JSON предусмотрены два списка строк `ru` и `en`.

Входные приложения ttyd и OpenClash, архивы панелей, public R9 и RAM R9 нужны отдельно. Полная пересборка XWRT из этой копии пока не подтверждена. Сборочный ключ создаётся для собственной сборки. Образы официального канала подписывает сопровождающий XWRT.

## R18 — сборка с заводскими BDF

[Входы R18](../sources/xr10000-26.12.22/SHA256SUMS) включают подписанный XWRT R17 (OTA-сборка 3) и MiWiFi RC01 1.1.56 или 1.1.16. Примените [r18/stage.py](../src/k6.18.68/r18/stage.py) к подготовленному дереву R17 и пересоберите `package/kernel/mac80211`. Сверьте [APK r83](../sources/xr10000-26.12.22/APK.SHA256SUMS). Запустите [r18/repack.py](../src/k6.18.68/r18/repack.py) с путями к образу R17, файлу MiWiFi, новому рабочему каталогу и `--po2lmo <путь к po2lmo> --packages <каталог APK r83> --apk <путь к apk> --build 2`. Скрипт проверяет входы, собирает новый SquashFS и переносит три заводских BDF. Для `sign_rootfs.py` укажите `--base-sha256` из манифеста R18 и `--release-version 26.12.22_XR10000 --ota-revision 18 --ota-build 2`. При проверке образа используется RAM FIT 26.12.20.

## Проверка опубликованного sysupgrade

Установите инструменты OpenWrt `fwtool`, `usign` и `ucert`. Сверьте SHA-256 ZIP и извлечённого `.bin` по [странице выпуска](../releases/XWRT_26.12.22_XR10000/README.md). Из корня репозитория:

```sh
release=xwrt/releases/XWRT_26.12.22_XR10000
key=xwrt/signing/KEY_XWRT_XR10000.pub
image=XWRT_26.12.22_XR10000.bin
verify_dir=$(mktemp -d)
usign -V -p "$key" -m "$release/XWRT-OTA.json" -x "$release/XWRT-OTA.json.sig"
fwtool -T -s "$verify_dir/image.ucert" "$image" > "$verify_dir/payload.bin"
ucert -V -p "$key" -c "$verify_dir/image.ucert" -m "$verify_dir/payload.bin"
```

Для перехода с MiWiFi исходники U-Boot и сборщик находятся в [src/stock-migration/uboot](../src/stock-migration/uboot), а контрольные суммы и открытые подписи компонентов – в [sources/stock-migration](../sources/stock-migration).
