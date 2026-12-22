# Входы базового дерева XWRT XR10000

Публичный NAND и RAM FIT R9 служат исходными образами.
Подписанный `public-r9.bin` также используется для воспроизведения
[закреплённого Factory](../../stock-migration/FACTORY.md). Файлы приложений
для подготовки дерева находятся в `applications/` рядом с манифестом
на Mac, в Ubuntu и в комплекте Golden на DVserver. В Ubuntu они
также доступны через жёсткие ссылки в `/xwrt/k6.18.68/inputs/`.
[SHA-256 приложений](APPLICATIONS.SHA256) · [SHA-256 R9](SHA256SUMS).

Для пересборки XWRT используются конфигурация `BUILD.config`,
124 скомпилированных APK из `packages/`, включая `kmod-nfnetlink-queue`,
`kmod-nft-queue`, `pppossh-7` и
`luci-app-xwrt-leds-1.1.0-r5`, и `ram.cpio`.
[SHA-256 APK](APK.SHA256SUMS) · [SHA-256 конфигурации, CPIO и NAND FIT](BUILD.SHA256SUMS).
Проверенные FIT закреплены в `nand.itb` и в каталоге выпуска.
Инструменты `apk`, `fwtool`, `ucert`, `usign` и библиотеки для Ubuntu ARM64
хранятся в `host-tools/`. Проверка выполняется из этого каталога командой
`sha256sum -c ../HOST.SHA256SUMS`. Копии комплекта есть на Mac, в Ubuntu
и в `sources/` текущего выпуска на DVserver.
[SHA-256 инструментов сборки](HOST.SHA256SUMS).

Сборочное дерево Ubuntu находится в `/xwrt/k6.18.68/code/xwrt`, входы в `/xwrt/k6.18.68/inputs/xr10000-26.12.22/base`. Состав комплекта обновляется вместе с внутренней ревизией. Пакеты хоста с обновлёнными рецептами загружены и проверены OpenWrt по их закреплённым SHA-256. Исходные образы, APK и скомпилированный CPIO хранятся вне Git. [Порядок сборки](../../../src/k6.18.68/README.md#сборка-xwrt-261220-xr10000).
