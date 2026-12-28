# Сборка XWRT 26.12.26 XR10000

**Русский** · [English](BUILD.en.md)

Для Xiaomi Router 10000 (RC01). Цель OpenWrt – `qualcommbe/ipq95xx`, профиль – `DEVICE_xiaomi_be10000`, ядро – Linux 6.18.71 LTS. Сценарий собирает sysupgrade и RAM FIT для восстановления.

| Компонент | Источник |
| --- | --- |
| OpenWrt, ядро, фиды и код платы | [Исходники и лицензии](SOURCES.md) |
| Рецепт и проверка образов | [Сценарий сборки](../src/build-from-source.sh) · [Проверка образов](../src/be10000/verify_artifacts.py) |
| Установка на Xiaomi Router 10000 | [Инструкция по установке](INSTALL.md) |

## Полная сборка из исходников

Используйте Ubuntu 26.04 LTS на ARM64 с Python 3.12 или новее. Для рабочего каталога выберите файловую систему с учётом регистра, например ext4, и путь без пробелов. Оставьте как минимум 40 ГБ свободного места для исходников, toolchain и промежуточных файлов.

```sh
sudo apt update
sudo apt install build-essential bc bison flex gawk gettext git gperf cpio curl file \
  ca-certificates diffutils patch tar \
  libelf-dev libncurses-dev libssl-dev python3 python3-dev python3-setuptools \
  rsync unzip wget zlib1g-dev zstd pahole kmod squashfs-tools \
  device-tree-compiler u-boot-tools
```

Выполните сборку от обычного пользователя. Хеш в команде `git checkout` закрепляет проверенный исходный код. Рабочий каталог `xwrt-build` будет создан на этапе `prepare`.

```sh
git clone --filter=blob:none --single-branch https://github.com/daniel-vald/XWRT.git
cd XWRT
git checkout --detach a6ec5c3b08a5fe54ac776a739312dd00f196f83c
work="$(dirname "$PWD")/xwrt-build"

bash xwrt/src/build-from-source.sh prepare "$work"
bash xwrt/src/build-from-source.sh compile "$work"
bash xwrt/src/build-from-source.sh finish "$work"
(cd "$work/output" && sha256sum -c SHA256SUMS)
```

Сценарий загружает закреплённые сборочные входы и данные радио RC01, проверяет SHA-256 и собирает образы через OpenWrt. Для ограничения параллелизма используйте `JOBS=4 bash xwrt/src/build-from-source.sh compile "$work"`.

В `$work/output/` будут `XWRT_26.12.26_XR10000-local.bin`, `recovery.itb`, `SHA256SUMS`, открытый ключ `build.pub` и локальные файлы подписи. Храните `build.sec` отдельно и закрывайте к нему доступ. Контрольные суммы локальной сборки отличаются от опубликованного выпуска. Перед установкой локального sysupgrade настройте доверие к его открытому ключу и выполните `sysupgrade -T` на целевом роутере.

Готовые сторонние приложения и данные радио берутся из закреплённых архивов. Остальной состав образов собирается в OpenWrt.

## Проверка сборки

Чистая сборка проверена на Ubuntu 26.04.1 ARM64 с восемью vCPU. Получены sysupgrade 68,55 МБ и recovery FIT 28,39 МБ. С опубликованным sysupgrade совпали 349 имён пакетов и ABI ядра. Сценарий проверил зависимости всех 112 установленных модулей ядра, подпись, модель, FIT, SquashFS и SHA-256 обоих образов.
