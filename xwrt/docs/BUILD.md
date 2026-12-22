# Сборка XWRT XR10000

**Русский** · [English](BUILD.en.md)

Профиль XWRT – `qualcommbe/ipq95xx`, `DEVICE_xiaomi_be10000`, AArch64 Cortex-A53, Linux 6.18.68. Пакеты используют APK и ABI ядра этой сборки.

| Что нужно | Где находится |
| --- | --- |
| Закреплённые версии OpenWrt, feeds, Linux и платы | [Исходники и лицензии](SOURCES.md) |
| DTS, интеграция PPE, ath12k и SFP | [Исходники платы](../sources/be10000), [патчи платы](../src/be10000), [серия Linux 6.18.68](../src/k6.18.68) |
| Утилиты и приложения XWRT | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [индикаторы](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI и службы](../src/be10000/product-root) |
| Конфигурации и контрольные суммы | [Конфигурация XWRT](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [входные образы](../sources/xr10000-26.12.22/base/SHA256SUMS), [бинарные приложения](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

Исходники сборки 3 закреплены тегом [`XWRT_26.12.22_XR10000-R18-build3`](https://github.com/daniel-vald/XWRT/tree/XWRT_26.12.22_XR10000-R18-build3). [Скачайте ZIP исходников закреплённого тега](https://github.com/daniel-vald/XWRT/archive/refs/tags/XWRT_26.12.22_XR10000-R18-build3.zip) или выберите этот тег в Git.

## Получение сборочных входов

Используйте Linux с файловой системой, чувствительной к регистру, Python 3.12+, `curl`, `unzip`, `squashfs-tools`, `device-tree-compiler` и `u-boot-tools`. Для компиляции установите [зависимости OpenWrt](https://openwrt.org/docs/guide-developer/build-system/install-buildsystem).

Ветка `main` содержит исходники и контрольные суммы. Входные бинарные файлы доступны в [выпуске R18](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18). Из корня клонированного репозитория выполните в Bash:

```sh
repo=$(git rev-parse --show-toplevel)
inputs="$repo/xwrt/inputs"
release_inputs="$inputs/xr10000-26.12.22"
checksums="$repo/xwrt/sources/xr10000-26.12.22/BUILD_INPUTS.SHA256"
download=$(mktemp -d)
release_url=https://github.com/daniel-vald/XWRT/releases/download/XWRT_26.12.22_XR10000-R18
mkdir -p "$inputs"

get_inputs() (
  set -e
  archive="XWRT_26.12.22_XR10000-R18-$1.zip"
  curl -fL --retry 5 --retry-all-errors "$release_url/$archive" -o "$download/$archive"
  cd "$download"
  grep -F "  $archive" "$checksums" | sha256sum -c -
  unzip -oq "$archive" -d "$inputs"
  cd "$inputs"
  sha256sum -c "$1.SHA256SUMS"
)
get_inputs build-inputs
```

Основной архив содержит исходный BDF платы, `qcn9274-regdb.bin`, OpenClash, ttyd, AdGuard Home, Mihomo, панели, закреплённые APK и инструменты сборки. Его содержимое распаковывается непосредственно в `xwrt/inputs/`. Для подготовки исходного дерева используется BDF R17 (`5e57e56f…`). Заводские BDF R18 переносятся при пересборке SquashFS.

Для Ubuntu ARM64 26.04 в архиве есть проверенные `apk`, `po2lmo`, `fwtool`, `ucert`, `usign` и библиотеки:

```sh
host="$release_inputs/base/host-tools"
export PATH="$host/bin:$PATH"
export LD_LIBRARY_PATH="$host/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
```

На x86-64 и других архитектурах используйте соответствующие инструменты хоста из закреплённого дерева OpenWrt/LuCI. Передавайте их пути в `--apk` и `--po2lmo` и добавьте `fwtool`, `ucert`, `usign` в `PATH`.

## Пересборка публичного содержимого R18

Проверенный путь воспроизводит R18 на ABI ядра R17 с пятью APK r83 из основного архива. Подписанный вход R17 (OTA-сборка 3) скачайте из его [публичного выпуска](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.20_XR10000-R17). Образ MiWiFi 1.1.16 скачайте с сервера Xiaomi. Для проверки FIT также скачайте RAM-образ.

```sh
get_inputs recovery
r17_url=https://github.com/daniel-vald/XWRT/releases/download/XWRT_26.12.20_XR10000-R17
r17_zip=XWRT_26.12.20_XR10000.zip
curl -fL --retry 5 --retry-all-errors "$r17_url/$r17_zip" -o "$download/$r17_zip"
(cd "$download" && printf '%s  %s\n' 275537b1420647bd8e28981d7698749093ca856f69156bc179dcbdf11be251d0 "$r17_zip" | sha256sum -c -)
unzip -p "$download/$r17_zip" XWRT_26.12.20_XR10000.bin > "$release_inputs/r17-base.bin"
stock=miwifi_rc01_firmware_d6c13_1.1.16.bin
curl -fL --retry 5 --retry-all-errors "https://cdn.cnbj1.fds.api.mi-img.com/xiaoqiang/rom/rc01/$stock" -o "$release_inputs/$stock"
(cd "$release_inputs" && grep -E '  (r17-base.bin|recovery.itb|miwifi_rc01_firmware_d6c13_1.1.16.bin)$' "$repo/xwrt/sources/xr10000-26.12.22/SHA256SUMS" | sha256sum -c -)
(cd "$release_inputs" && sha256sum -c "$repo/xwrt/sources/xr10000-26.12.22/APK.SHA256SUMS")
```

Для сборки 3 дополнительно нужны архив AdGuard Home и шесть закреплённых APK OpenWrt. Загрузите дополнительный архив из [публикации сборки 3](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.22_XR10000-R18).

```sh
build3_zip=XWRT_26.12.22_XR10000-R18-build3-inputs.zip
updates="$release_inputs/build3"
mkdir -p "$updates"
curl -fL --retry 5 --retry-all-errors "$release_url/$build3_zip" -o "$download/$build3_zip"
(cd "$download" && grep -F "  $build3_zip" "$repo/xwrt/releases/XWRT_26.12.22_XR10000/SHA256SUMS" | sha256sum -c -)
unzip -oq "$download/$build3_zip" -d "$updates"
(cd "$updates" && sha256sum -c SHA256SUMS)
```

Пересборку SquashFS выполняйте с правами root в Linux, чтобы сохранить владельцев файлов и специальные файлы. В том же окружении выполните:

```sh
work=$(mktemp -d)
src="$repo/xwrt/src"
python3 "$src/k6.18.68/r18/repack.py" "$release_inputs/r17-base.bin" \
  "$release_inputs/$stock" "$work/repack" --build 3 --updates "$updates" \
  --po2lmo "$(command -v po2lmo)" --packages "$release_inputs/packages" --apk "$(command -v apk)"
cmp "$work/repack/packages.manifest" "$repo/xwrt/releases/XWRT_26.12.22_XR10000/XWRT_26.12.22_XR10000.manifest"
cat "$work/repack/root/etc/xwrt-build-id"
```

У контрольной пересборки ROM идентификатор `a317d528a02c1f58047a8cef4929fdfc19b68f41f2fe15cd4eb07e4ecd7bb276`. Для получения своего подписанного sysupgrade создайте собственный ключ и сертификат:

```sh
umask 077
usign -G -s "$work/build.sec" -p "$work/build.pub" -c 'XWRT local build'
chmod 600 "$work/build.sec"
ucert -I -c "$work/build.ucert" -s "$work/build.sec" -p "$work/build.pub"
python3 "$src/be10000/sign_rootfs.py" "$release_inputs/r17-base.bin" \
  "$work/repack/root.squashfs" "$work/XWRT_R18-local.bin" \
  --secret-key "$work/build.sec" --public-key "$work/build.pub" --certificate "$work/build.ucert" \
  --base-sha256 405d19c5a5857697a1275875a20bd5c4369db0938bcda1b38428da7b3ed1ca20 \
  --release-version 26.12.22_XR10000 --ota-revision 18 --ota-build 3
python3 "$src/be10000/verify_artifacts.py" "$work/XWRT_R18-local.bin" "$release_inputs/recovery.itb" \
  --autowan --product --hardware --offload --public-wifi --kernel-version 6.18.68 \
  --release-version 26.12.22_XR10000 --ram-release-version 26.12.20_XR10000
```

Штатный OTA-канал принимает подпись сопровождающего XWRT. Для эксплуатации собственной сборки необходимо отдельно настроить доверие к своему ключу и проверить `sysupgrade -T` на устройстве.

## Подготовка дерева платы из исходников

Для обычной компиляции OpenWrt используйте непривилегированного пользователя. Рецепты привязаны к исходному коммиту `main`. После загрузки основного архива:

```sh
build=$(mktemp -d /tmp/xwrt-build.XXXXXX)
board="$repo/xwrt/sources/be10000"
src="$repo/xwrt/src"
git worktree add --detach "$build" 2e42fc0fd297ffd7290d438edd038efcb2a629d6
git -C "$build" rev-parse HEAD > "$build/.xwrt-openwrt-revision"
python3 "$src/be10000/board.py" "$build" "$board" "$inputs/board-xiaomi_be10000.qcn9274"
python3 "$src/be10000/stage_offload.py" "$build" "$board" "$inputs/qcn9274-regdb.bin"
translation="$src/home-luci"
mkdir -p "$translation/root/usr/lib/lua/luci/i18n"
po2lmo "$translation/openclash.ru.po" "$translation/root/usr/lib/lua/luci/i18n/openclash.ru.lmo"
python3 "$src/be10000/stage_home.py" "$build" "$inputs"
git -C "$build" diff --stat
```

Скрипты проверяют закреплённые SHA-256 и ревизии. Загрузите [закреплённые версии Packages и LuCI](SOURCES.md), подключите их через `src-link` в `feeds.conf` и запишите ревизии каждого feed в `.xwrt-revision` до вызова `stage_web.py`. Для перехода на 6.18.68 применяются `kernel-6.18.patch`, общие патчи из `openwrt-0e2b0b68295c.patch` (кроме `target/linux/generic/kernel-6.18` и `target/linux/generic/hack-6.18/904-debloat_dma_buf.patch`), затем `ppe-conntrack.patch`.

Скрипты `r10/stage.py` и `r18/stage.py` относятся к подготовленным деревьям предыдущих ревизий. Для пересборки ath12k из подготовленного дерева R17 примените `r18/stage.py <дерево OpenWrt>`, затем выполните в этом дереве `make package/kernel/mac80211/clean` и `make -j8 V=s package/kernel/mac80211/compile`. Используйте пять полученных APK версии `6.18.68.7.2-r83` при вызове `r18/repack.py`.

Для воспроизведения базовой цепочки R9 скачайте дополнительные входы через `get_inputs r9-nand`, `get_inputs r9-ram` и `get_inputs base-cpio`. В `release_inputs/base` находятся конфигурация `BUILD.config`, APK, NAND FIT и RAM CPIO. Скрипты `r10/repack.py` и `r10/build_fit.sh` собирают SquashFS и FIT из этого комплекта. Полная компиляция всего дерева с нуля пока не подтверждена. Подготовка платы и пересборка R18 из опубликованных входов проверены отдельно.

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
