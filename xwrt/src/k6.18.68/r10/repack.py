#!/usr/bin/env python3
"""Rebuild the XWRT 26.12.20 public and recovery ROMs from R9."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

SRC = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(SRC), str(SRC / 'be10000'), str(SRC / 'k6.18.68')]
from build_base import TAR_BOARD, require, sha256, unpack
from ota.stage import stage as stage_ota
from update_rom import installed_packages, write_build_id
from verify_artifacts import initramfs_archive, verify_fit

OLD = '26.12.16_XR10000'
NEW = '26.12.20_XR10000'
KERNEL = '6.18.68'
ADDITIONS = {'kmod-nft-socket', 'kmod-nf-socket', 'kmod-inet-diag', 'kmod-netlink-diag',
             'kmod-nfnetlink-queue', 'kmod-nft-queue', 'luci-app-xwrt-leds',
             'pppossh', 'luci-proto-pppossh', 'luci-i18n-pppossh-ru'}
USERSPACE = {'apk-mbedtls', 'firewall4', 'hostapd-common', 'wpad-basic-mbedtls',
             'netifd', 'wifi-scripts', 'luci-app-autowan', 'libuclient20201210',
             'uclient-fetch', 'libucode20261009', 'ucode', 'ucode-mod-digest',
             'ucode-mod-fs', 'ucode-mod-log', 'ucode-mod-math', 'ucode-mod-nl80211',
             'ucode-mod-rtnl', 'ucode-mod-ubus', 'ucode-mod-uci', 'ucode-mod-uloop'}


def required_packages(original):
    return {name for name in original if name == 'kernel' or name.startswith('kmod-') or name in USERSPACE} | ADDITIONS


def extract_image(variant, image, expected, work):
    work.mkdir()
    root = work / 'root'
    if variant == 'ram':
        require(sha256(image) == expected, 'Unexpected RAM input')
        payload = verify_fit(image, work, ram=True, product=True, kernel_version=KERNEL,
                             models=(b'Xiaomi Router 10000',))
        root.mkdir()
        subprocess.run(['cpio', '--extract', '--make-directories', '--preserve-modification-time',
                        '--quiet', '--no-absolute-filenames'], cwd=root, input=initramfs_archive(payload), check=True)
        require((root / 'init').is_file(), 'Missing recovery entry point')
    else:
        unpack(image, expected, TAR_BOARD, work / 'input')
        subprocess.run(['unsquashfs', '-no-progress', '-processors', '6', '-d', root, work / 'input/root'], check=True)
    return root


def collect_packages(names, bin_dir, destination):
    destination.mkdir(exist_ok=True)
    available = list(bin_dir.rglob('*.apk'))
    packages = {}
    for name in sorted(names):
        prefix = name + '-'
        candidates = [p for p in available if p.name.startswith(prefix) and
                      p.name[len(prefix):len(prefix) + 1].isdigit()]
        require(len(candidates) == 1, f'Expected one compiled APK for {name}, got {candidates}')
        src = candidates[0]
        dst = destination / src.name
        if dst.exists():
            require(sha256(src) == sha256(dst), f'Changed pinned input {dst.name}')
        else:
            shutil.copyfile(src, dst)
        packages[name] = dst
    (destination.parent / 'APK.SHA256SUMS').write_text(''.join(f'{sha256(p)}  packages/{p.name}\n' for p in packages.values()))
    return packages


def update_packages(root, original, packages, apk):
    names = required_packages(original)
    expected = original.copy()
    for name in names:
        expected[name] = packages[name].stem.removeprefix(name + '-')
    require(expected['kernel'].startswith(KERNEL + '~') and expected['kernel'] != original['kernel'],
            'Expected the new kernel ABI')
    for name, marker in {
        'kmod-ath12k': '.7.2-r82', 'apk-mbedtls': '3.0.10_git20261208',
        'firewall4': '3722eadc-r3', 'luci-app-autowan': '1.0.0-r5',
        'hostapd-common': '96e58eab-r5', 'wpad-basic-mbedtls': '96e58eab-r5',
        'netifd': '9cc9a5aa-r2', 'wifi-scripts': '1.0-r8',
        'luci-app-xwrt-leds': '1.1.0-r5',
        'pppossh': '7',
    }.items():
        if name in names:
            require(marker in expected[name], f'Unexpected version of {name}: {expected[name]}')

    world = root / 'etc/apk/world'
    before = world.read_text().splitlines()
    old_pin = f"kernel={original['kernel']}"
    require(before.count(old_pin) == 1, 'Unexpected kernel pin')
    lock = root / 'lib/apk/db/lock'
    had_lock = lock.exists()
    subprocess.run([apk, '--root', root, '--repositories-file', '/dev/null', '--no-network',
                    '--cache=no', '--logfile=no', '--allow-untrusted', 'add', '--scripts=no',
                    '--commit-hooks=no', '--force-reinstall', *[packages[name] for name in sorted(names)]], check=True)
    if not had_lock:
        lock.unlink(missing_ok=True)
    actual = installed_packages(root)
    require(actual == expected, 'Unexpected package changes: ' + ', '.join(
        f'{n}: {actual.get(n)} / {expected.get(n)}' for n in actual.keys() | expected.keys() if actual.get(n) != expected.get(n)))

    # Validate the kernel ABI and retain checksum pins for replaced packages.
    database = (root / 'lib/apk/db/installed').read_text()
    checksums = {}
    for record in database.strip().split('\n\n'):
        fields = dict(line.split(':', 1) for line in record.splitlines() if line[:2] in {'P:', 'D:', 'C:'})
        name = fields.get('P', '')
        if name.startswith('kmod-'):
            require(f"kernel={actual['kernel']}" in fields.get('D', '').split(),
                    f"Wrong kernel ABI dependency in {name}")
        if name in names and 'C' in fields:
            checksums[name] = fields['C']

    adjusted = []
    for entry in before:
        name, sep, _ = entry.partition('><')
        if sep and name in names:
            require(name in checksums, f'Missing checksum for {name}')
            adjusted.append(f'{name}><{checksums[name]}')
            continue
        name, sep, version = entry.partition('=')
        adjusted.append(f'{name}={expected[name]}' if sep and name in names and version == original.get(name) else entry)
    present = {entry.partition('><')[0].partition('=')[0] for entry in adjusted}
    adjusted.extend(sorted(ADDITIONS - present))
    world.write_text('\n'.join(adjusted) + '\n')

    require(sorted(p.name for p in (root / 'lib/modules').iterdir()) == [KERNEL], 'Unexpected modules directory')
    return actual


def finalize(root, variant, packages, work, ota_revision=None, ota_build=1):
    for path in ('etc/openwrt_release', 'usr/lib/os-release'):
        file = root / path
        text = file.read_text()
        require(OLD in text, f'Missing input release in {path}')
        file.write_text(text.replace(OLD, NEW).replace(OLD.lower(), NEW.lower()))
    if variant == 'public':
        defaults = root / 'etc/uci-defaults/99-xwrt-wifi'
        config = defaults.read_text()
        require(config.count('set wireless.radio0.htmode=EHT160') == 1, 'Unexpected public Wi-Fi default')
        for radio, channel in ((0, 36), (2, 1)):
            setting = f'set wireless.radio{radio}.channel={channel}\n'
            require(config.count(setting) == 1, f'Unexpected public Wi-Fi channel for radio{radio}')
            config = config.replace(setting, f'set wireless.radio{radio}.country=US\n{setting}')
        defaults.write_text(config)
    require((root / 'usr/libexec/xwrt-autowan').read_bytes() ==
            (SRC / 'be10000/autowan/files/usr/libexec/xwrt-autowan').read_bytes(), 'Auto WAN package mismatch')
    require((root / 'etc/rc.d/S24xwrt-autowan').is_symlink(), 'Missing Auto WAN boot link')
    require('flowtable_devices_changed' in (root / 'usr/share/ucode/fw4.uc').read_text(), 'Missing flowtable reconciliation')
    require((root / 'etc/uci-defaults/98-xwrt-indicators').is_file(), 'Missing LED initialization')
    require((root / 'etc/rc.d/S98xwrt-indicators').is_symlink(), 'Missing indicators reload service')
    advanced_leds = root / 'www/luci-static/resources/view/system/leds.js'
    source = advanced_leds.read_text()
    description = ",_('Customizes the behaviour of the device <abbr title=\"Light Emitting Diode\">LED</abbr>s if possible.')"
    require(source.count(description) == 1, 'Unexpected advanced LED description')
    render = 'return m.render();}});'
    require(source.count(render) == 1, 'Unexpected advanced LED render method')
    stylesheet = "E('link',{'rel':'stylesheet','href':L.resource('xwrt/led-modes.css')})"
    advanced_leds.write_text(source.replace(description, '').replace(render,
        f"return m.render().then(node=>E('div',[{stylesheet},node]));}}}});"))
    netdev = root / 'www/luci-static/resources/view/system/led-trigger/netdev.js'
    source = netdev.read_text()
    last_mode = "o.value('rx',_('Receive'));"
    require(source.count(last_mode) == 1, 'Unexpected netdev LED modes')
    netdev.write_text(source.replace(last_mode, last_mode + 'o.display_size=o.keylist.length;'))
    system_menu = root / 'usr/share/luci/menu.d/luci-mod-system.json'
    menu = json.loads(system_menu.read_text())
    require(menu['admin/system/leds'].pop('title') == 'LED Configuration', 'Unexpected stock LED menu')
    system_menu.write_text(json.dumps(menu, ensure_ascii=False, indent='\t') + '\n')
    ui = root / 'www/luci-static/resources/ui.js'
    source = ui.read_text()
    # Retain the menu for the current page; reload the server tree on navigation.
    for before, after in (
        ("if(this.menu==null)\nthis.menu=session.getLocalData('menu');", ""),
        ("session.setLocalData('menu',this.menu);", ""),
        ("flushCache(){session.setLocalData('menu',null);}", "flushCache(){this.menu=null;session.setLocalData('menu',null);}"),
    ):
        require(source.count(before) == 1, 'Unexpected LuCI menu cache implementation')
        source = source.replace(before, after)
    ui.write_text(source)
    if ota_revision is not None:
        for path in ('usr/sbin/xwrt-extroot-prepare', 'lib/functions/xwrt-extroot-upgrade.sh',
                     'lib/upgrade/xwrt-backup.sh'):
            shutil.copyfile(SRC / 'be10000/product-root' / path, root / path)
    if variant != 'ram' and ota_revision is not None:
        stage_ota(root, ota_revision, ota_build)
    if ota_revision is not None:
        key = SRC.parent / 'signing/KEY_XWRT_XR10000.pub'
        shutil.copyfile(key, root / 'etc/opkg/keys/c1f865399a0f8df1')
    write_build_id(root)
    (work / 'packages.manifest').write_text(''.join(f'{name} - {version}\n' for name, version in sorted(packages.items())))
    if variant == 'ram':
        files = sorted(bytes(p.relative_to(root)) for p in root.rglob('*'))
        with (work / 'ram.cpio').open('xb') as archive:
            subprocess.run(['cpio', '--quiet', '--null', '-o', '-H', 'newc', '--reproducible'], cwd=root,
                           input=b'\0'.join([b'.', *files, b'']), stdout=archive, check=True)
    else:
        subprocess.run(['mksquashfs', root, work / 'root.squashfs', '-noappend', '-comp', 'xz',
                        '-b', '262144', '-no-xattrs', '-processors', '6', '-no-progress'], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('bin', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--apk', type=Path, required=True)
    parser.add_argument('--ota-revision', type=int)
    parser.add_argument('--ota-build', type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.ota_build <= 999999 or (args.ota_build != 1 and args.ota_revision is None):
        parser.error('Invalid OTA build')
    args.work.mkdir()
    expected = {name: digest for digest, name in (line.split() for line in (args.inputs / 'SHA256SUMS').read_text().splitlines())}
    roots = {}
    originals = {}
    for variant, name in (('public', 'public-r9.bin'), ('ram', 'ram-r9.itb')):
        root = extract_image(variant, args.inputs / name, expected[name], args.work / variant)
        roots[variant] = root
        originals[variant] = installed_packages(root)
    names = set().union(*(required_packages(original) for original in originals.values()))
    packages = collect_packages(names, args.bin, args.work / 'packages')
    for variant, root in roots.items():
        actual = update_packages(root, originals[variant], packages, args.apk)
        finalize(root, variant, actual, args.work / variant, args.ota_revision, args.ota_build)
        print(variant, len(actual), actual['kernel'], flush=True)


if __name__ == '__main__':
    main()
