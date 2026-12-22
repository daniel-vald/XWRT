# Входы базового дерева XWRT XR10000

Публичный NAND и RAM FIT R9 служат исходными образами.
Подписанный `public-r9.bin` также используется для воспроизведения
[закреплённого Factory](../../stock-migration/FACTORY.md). Файлы приложений
для подготовки дерева находятся в корне `xwrt/inputs/` после распаковки
основного архива. Остальные входы находятся в `xwrt/inputs/xr10000-26.12.22/base/`.
[Порядок загрузки](../../../docs/BUILD.md#получение-сборочных-входов) · [SHA-256 архивов](../BUILD_INPUTS.SHA256).
[SHA-256 приложений](APPLICATIONS.SHA256) · [SHA-256 R9](SHA256SUMS).

Для пересборки XWRT используются конфигурация `BUILD.config`,
124 скомпилированных APK из `packages/`, включая `kmod-nfnetlink-queue`,
`kmod-nft-queue`, `pppossh-7` и
`luci-app-xwrt-leds-1.1.0-r5`, и `ram.cpio`.
[SHA-256 APK](APK.SHA256SUMS) · [SHA-256 конфигурации, CPIO и NAND FIT](BUILD.SHA256SUMS).
Проверенные FIT закреплены в `nand.itb` и в каталоге выпуска.
Инструменты `apk`, `fwtool`, `ucert`, `usign`, `po2lmo` и библиотеки для Ubuntu ARM64
хранятся в `host-tools/`. Проверка всех файлов выполняется из `xwrt/inputs/`
командой `sha256sum -c build-inputs.SHA256SUMS` после загрузки архива.
[SHA-256 инструментов сборки](HOST.SHA256SUMS).

Состав комплекта обновляется вместе с внутренней ревизией. Пакеты хоста с обновлёнными рецептами загружены и проверены OpenWrt по их закреплённым SHA-256. Исходные образы, APK и скомпилированный CPIO доступны как сборочные вложения GitHub Releases. [Порядок сборки](../../../docs/BUILD.md).
