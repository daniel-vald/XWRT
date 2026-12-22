#!/usr/bin/env python3
"""Stage XWRT 26.12.20 changes onto the prepared 6.18.68 tree."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BOARD = HERE.parents[1] / 'be10000'
sys.path.insert(0, str(BOARD))
from board import insert, retail_radio_and_leds


def run(root, *args):
    subprocess.run(args, cwd=root, check=True)


def without_old_sfp(source):
    start = source.index('--- a/drivers/net/phy/sfp.c\n')
    end = source.index('--- a/drivers/net/ppp/ppp_generic.c\n', start)
    return source[:start] + source[end:]


def stage(root, from_source=False):
    if (root / '.xwrt-openwrt-revision').read_text().strip() != '2e42fc0fd297ffd7290d438edd038efcb2a629d6':
        raise ValueError('Unexpected base OpenWrt revision')
    marker = root / '.xwrt-r10-staged'
    if marker.exists():
        raise ValueError('r10 has already been staged')

    for patch in ('openwrt-main.patch', 'ath12k-direct-switch.patch'):
        run(root, 'git', 'apply', '--check', str(HERE / patch))
    target = root / 'target/linux/qualcommbe'
    dts = target / 'dts/ipq9570-be10000.dts'
    board = dts.read_text()
    wifi = root / 'package/network/config/wifi-scripts/files/lib/wifi/mac80211.uc'
    wifi_source = wifi.read_text()
    if from_source:
        # board.py already stages the retail ART cells, LED nodes and Wi-Fi defaults.
        if not all(f'nvmem-cells = <&macaddr_wifi{radio}>;' in board for radio in (1, 2, 3)):
            raise ValueError('Expected retail ART cells from board.py')
        if 'width = 80;\n\t\t\thtmode = "EHT";' not in wifi_source:
            raise ValueError('Expected BE10000 Wi-Fi defaults from board.py')
    else:
        board = retail_radio_and_leds(board)
        wifi_source = insert(wifi_source, 'width = 160;\n\t\t\thtmode = "EHT";',
                             'width = 80;\n\t\t\thtmode = "EHT";')

    for patch in ('openwrt-main.patch', 'ath12k-direct-switch.patch'):
        run(root, 'git', 'apply', str(HERE / patch))
    dts.write_text(board)
    wifi.write_text(wifi_source)
    shutil.copyfile(HERE / '0701-net-ppe-flush-Direct-Switch-queues-before-ring-teardown.patch',
                    target / 'patches-6.18/9904-ppe-flush-Direct-Switch-queues-before-ring-teardown.patch')
    shutil.copyfile(HERE / '0702-net-ppe-pin-Direct-Switch-nodes-to-PCIe-paths.patch',
                    target / 'patches-6.18/9905-ppe-pin-Direct-Switch-nodes-to-PCIe-paths.patch')
    helper = root / 'target/linux/generic/files/include/linux/soc/qcom/ipq-wifi.h'
    helper.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / 'ipq-wifi.h', helper)
    for patch in HERE.glob('75*-net-sfp-*.patch'):
        shutil.copyfile(patch, root / 'target/linux/generic/pending-6.18' / patch.name)
    # The donor's updated generic SFP quirk supersedes the older equivalent
    # hunk embedded in our PPE patch; retain one implementation in the tree.
    ppe = target / 'patches-6.18/9900-xwrt-integrate-ppe-direct-switch.patch'
    ppe.write_text(without_old_sfp(ppe.read_text()))

    mac = root / 'package/kernel/mac80211/Makefile'
    mac.write_text(insert(mac.read_text(), 'PKG_RELEASE:=73\n', 'PKG_RELEASE:=82\n'))
    stage_packages(root, from_source)


def stage_packages(root, from_source=False):
    marker = root / '.xwrt-r10-staged'
    for name in ('luci-app-autowan', 'luci-app-xwrt-leds'):
        package = root / 'package' / name
        source = BOARD / ('autowan' if name == 'luci-app-autowan' else 'leds')
        package.mkdir(exist_ok=True)
        run(root, 'rsync', '-a', '--exclude=__pycache__', '--exclude=.DS_Store',
            str(source) + '/', str(package) + '/')

    fw4 = root / 'package/network/config/firewall4'
    watcher = (BOARD / 'flowtable-watch.uc').read_text().splitlines()
    patch = (BOARD / 'firewall4-reconcile-wifi.patch').read_text()
    patch += ('--- /dev/null\n+++ b/root/usr/share/firewall4/flowtable-watch.uc\n'
              f'@@ -0,0 +1,{len(watcher)} @@\n')
    patch += ''.join(f'+{line}\n' for line in watcher)
    (fw4 / 'patches/900-xwrt-reconcile-wifi.patch').write_text(patch)
    recipe = fw4 / 'Makefile'
    recipe_source = recipe.read_text()
    if from_source:
        if 'PKG_RELEASE:=3\n' not in recipe_source:
            raise ValueError('Expected firewall4 release 3 from stage_home.py')
    else:
        recipe.write_text(insert(recipe_source, 'PKG_RELEASE:=2\n', 'PKG_RELEASE:=3\n'))
    for package, release in (('package/network/config/wifi-scripts', 7),
                             ('package/network/config/netifd', 1)):
        recipe = root / package / 'Makefile'
        recipe.write_text(insert(recipe.read_text(), f'PKG_RELEASE:={release}\n',
                                 f'PKG_RELEASE:={release + 1}\n'))

    translation = root / 'package/feeds/luci/luci-proto-pppossh/po/ru/pppossh.po'
    translation.parent.mkdir(parents=True, exist_ok=True)
    if translation.exists():
        raise ValueError('Unexpected existing PPPoSSH Russian translation')
    shutil.copyfile(HERE / 'pppossh.ru.po', translation)
    pppossh = root / 'package/feeds/packages/pppossh'
    patch = HERE.parent / 'r11/pppossh-service-home.patch'
    run(pppossh, 'git', 'apply', '--check', str(patch))
    run(pppossh, 'git', 'apply', str(patch))
    for cache in ('tmp/info/.packageinfo-feeds_luci_luci-proto-pppossh',
                  'tmp/.packageinfo', 'tmp/.config-package.in'):
        (root / cache).unlink(missing_ok=True)

    config = root / '.config'
    content = config.read_text()
    values = {
        'CONFIG_VERSION_NUMBER': '"26.12.20_XR10000"',
        'CONFIG_PACKAGE_kmod-nft-socket': 'y', 'CONFIG_PACKAGE_kmod-nf-socket': 'y',
        'CONFIG_PACKAGE_kmod-nfnetlink-queue': 'y', 'CONFIG_PACKAGE_kmod-nft-queue': 'y',
        'CONFIG_PACKAGE_kmod-inet-diag': 'y', 'CONFIG_PACKAGE_kmod-netlink-diag': 'y',
        'CONFIG_PACKAGE_luci-app-xwrt-leds': 'y',
        'CONFIG_PACKAGE_pppossh': 'y', 'CONFIG_PACKAGE_luci-proto-pppossh': 'y',
        'CONFIG_PACKAGE_luci-i18n-pppossh-ru': 'y',
    }
    for key, value in values.items():
        content = re.sub(rf'^(?:{re.escape(key)}=.*|# {re.escape(key)} is not set)\n', '', content, flags=re.M)
        content += f'{key}={value}\n'
    config.write_text(content)
    marker.write_text('r10 staged from OpenWrt 2d24f29 and the BE10000 board integration f8dd456\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tree', type=Path)
    parser.add_argument('--from-source', action='store_true',
                        help='Use the tree prepared by the current board.py and stage_home.py')
    args = parser.parse_args()
    stage(args.tree.resolve(), args.from_source)
