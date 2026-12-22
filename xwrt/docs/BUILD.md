# Сборка XWRT XR10000

**Русский** · [English](BUILD.en.md)

Профиль XWRT – `qualcommbe/ipq95xx`, `DEVICE_xiaomi_be10000`, AArch64 Cortex-A53, Linux 6.18.68. Пакеты используют APK и ABI ядра этой сборки.

| Что нужно | Где находится |
| --- | --- |
| Закреплённые версии OpenWrt, feeds, Linux и платы | [Исходники и лицензии](SOURCES.md) |
| DTS, интеграция PPE, ath12k и SFP | [Исходники платы](../sources/be10000), [патчи платы](../src/be10000), [серия Linux 6.18.68](../src/k6.18.68) |
| Утилиты и приложения XWRT | [Auto WAN](../src/be10000/autowan), [NFC](../src/be10000/nfc), [индикаторы](../src/be10000/leds), [OTA](../src/be10000/ota), [LuCI и службы](../src/be10000/product-root) |
| Конфигурации и контрольные суммы | [Конфигурация XWRT](../sources/xr10000-26.12.22/base/BUILD.config), [APK](../sources/xr10000-26.12.22/base/APK.SHA256SUMS), [входные образы](../sources/xr10000-26.12.22/base/SHA256SUMS), [бинарные приложения](../sources/xr10000-26.12.22/base/APPLICATIONS.SHA256) |

Исходники опубликованного образа сборки 3 закреплены тегом [`XWRT_26.12.22_XR10000-R18-build3`](https://github.com/daniel-vald/XWRT/tree/XWRT_26.12.22_XR10000-R18-build3). Для воспроизведения опубликованного выпуска доступен [ZIP исходников этого тега](https://github.com/daniel-vald/XWRT/archive/refs/tags/XWRT_26.12.22_XR10000-R18-build3.zip). Для полной компиляции используйте исправленную цепочку в текущей ветке `main`.

## Полная сборка из исходников

Для полного построения Linux, toolchain, пакетов OpenWrt, NAND и RAM FIT используйте Ubuntu с файловой системой, чувствительной к регистру. Для сборки 3 исходники R18 берутся из текущей ветки `main` с исправленной цепочкой подготовки. Используйте Python 3.12+ и новый каталог без пробелов на диске со свободным местом для toolchain, исходников и промежуточных файлов. Установите зависимости в Ubuntu.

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

23.12.2026 цепочка из чистого клона GitHub проверена в Ubuntu 26.04.1 ARM64 на восьми vCPU. Собраны NAND 66,69 МБ и recovery FIT 56,84 МБ. В NAND совпали все 335 имён пакетов и 301 полная версия, включая ABI ядра R18. Остальные 34 версии относятся к base-files и LuCI и отличаются форматом идентификаторов Git. В RAM – 323 пакета. Проверены модель, FIT, SquashFS, подпись, все зависимости kmod от ABI и SHA-256 образов. Тест выполнен в среде сборки без загрузки на роутере.

## Получение сборочных входов

Далее описана пересборка опубликованного R18 из готового R17 с закреплёнными APK. Сценарий полной компиляции выше самостоятельно получает свои входы.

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
