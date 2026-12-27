# Входы XWRT 26.12.26 XR10000 R19

Базовое дерево и входы R18 закреплены в [процедуре R19](../../src/k6.18.68/r19/README.md).
`BUILD.config`, `feeds.buildinfo` и `version.buildinfo` получены из
собранного дерева `qualcommbe/ipq95xx`. Дополнительные коммиты OpenWrt,
Packages и LuCI закреплены в сценариях R19.

Ядро NAND – Linux 6.18.71, установленный APK ABI –
`6.18.71~aab5cd623b532e51cb279b92db245e87-r1`.
[Публичный ключ APK](APK.pub.pem) входит в ROM. Закрытый ключ относится
к сборочному комплекту и хранится в закрытом каталоге подписи.

RAM FIT с Linux 6.18.68 остаётся частью комплекта восстановления.
SHA-256 `dcc5f1e5708bf1b0324082e1be6442952dce5c6295e7f98f9769504c409ef211`.
Установочный ZIP MiWiFi совпадает с закреплённым комплектом Factory.
[Опубликованный комплект R19](https://github.com/daniel-vald/XWRT/releases/tag/XWRT_26.12.26_XR10000-R19).
