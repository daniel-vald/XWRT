#!/usr/bin/env python3
"""Rebuild the signed XWRT R17/3 public ROM with the R18 board and LuCI changes."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

SRC = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(SRC), str(SRC / 'be10000'), str(SRC / 'k6.18.68')]
from build_base import TAR_BOARD, require, unpack
from stage_payloads import stage_adguardhome
from stock_bdf import build_stock_board, stock_records
from update_rom import installed_packages, write_build_id

BASE_SHA = '405d19c5a5857697a1275875a20bd5c4369db0938bcda1b38428da7b3ed1ca20'
OLD = '26.12.20_XR10000'
VERSION = '26.12.22_XR10000'
REVISION = 18
STATIC = 'www/luci-static/resources'
RADIO_PACKAGES = ('kmod-ath', 'kmod-ath12k', 'kmod-cfg80211', 'kmod-mac80211', 'kmod-qcom-qmi-helpers')
RADIO_VERSION = '6.18.68.7.2-r83'
ADGUARDHOME_VERSION = '1.0.3-r1'
ADGUARDHOME_SHA256 = '87ccc0d235f4d6b1746ca173d4df9e6badda0a03ff91c499c4bf6d2df78cee45'
BUILD3_PACKAGES = {
    'ca-bundle': ('20261130-r1', '97a23a62c5a37b8ef0ef50c76e362c9589603090cf3c1c73d5053846fa037864'),
    'libelf1': ('0.197-r1', '943fb97c6e479970aa7897238f776bf74b03c5b97e537f68404b55302a29238b'),
    'libopenssl3': ('3.5.10-r1', '92288348530b6542cc77b77822f2c2e5a4b60d1ce02a0a91dae5a0d0359ae491'),
    'libpcre2': ('10.50-r1', '69d293c5d2bfe4f4ed104709b77a013984fe3a4446ff2b6bd3155caf22138490'),
    'libustream-mbedtls20201210': (
        '2026.12.16~56be6cb4-r1', 'd6b828cd6a99d29a9df4472dc08428db373509877b334c01fd6429f4741387d7'),
    'zsh': ('5.9.3-r1', 'b2634b0479259a9b219c4bb134c3513170dbe2fe17c50932cbbf93c789d2a9ff'),
}
BUILD4_TLS_PACKAGES = {
    'libustream-mbedtls20201210': (
        '2026.12.16~56be6cb4-r2', 'f4387dc039eb17e1bf686c9c2a102b3ca471cac0d4233cbb334f7dd94fcb4f89'),
    'libuclient20201210': (
        '2026.12.14~33d346a8-r3', '2e6cc74586a976d16a49e0d509b022a06b6897cb330c5649d6808086cc31117f'),
    'uclient-fetch': (
        '2026.12.14~33d346a8-r3', 'cd5123328f4b9d6ea631e1c2d8adcf78af60a1aea1c7ab9ab454f3acafbee6a3'),
}


def replace(source, old, new):
    require(source.count(old) == 1, f'Expected one R17 marker: {old}')
    return source.replace(old, new)


def patch_wireless(path):
    source = path.read_text()
    for old, new in (
        ("'require uqr';", "'require uqr';'require xwrt.channels as xwrtChannels';"),
        ('if(radio){for(const band', 'this.be10000=!!radio;if(radio){for(const band'),
        ('no_outdoor:freq.no_outdoor}', 'no_outdoor:freq.no_outdoor,flags:freq.flags??[]}'),
        ("if(sel.vals)\nsel.vals.selected=sel.selectedIndex;",
         'const previous=sel.value;'),
        ('if(Number.isInteger(vals?.selected))sel.selectedIndex=vals.selected;',
         'if(Array.from(sel.options).some(option=>option.value===previous))sel.value=previous;'),
        ('this.setValues(chan,this.channels[band.value]);',
         "const width=elem.querySelector('.htmode').value;"
         'this.setValues(chan,this.be10000?xwrtChannels.filter(this.channels[band.value],band.value,width):'
         'this.channels[band.value]);'),
        ("bwdt.value=htval;chan.value=chval??(chan.options[0]?chan.options[0].value:'auto');",
         "if(Array.from(bwdt.options).some(option=>option.value===htval))bwdt.value=htval;"
         "this.toggleWifiChannel(elem);"
         "if(Array.from(chan.options).some(option=>option.value===chval))chan.value=chval;"),
        ("'change':L.bind(this.map.checkDepends,this.map)", "'change':L.bind(this.toggleWifiChannel,this,elem)"),
        ("return network.getWifiNetwork(s.section).then(function(radioNet){const hwtype",
         "return Promise.all([network.getWifiNetwork(s.section),L.resolveDefault(callBoardJSON(),{})])"
         ".then(function([radioNet,board]){const be10000=board.model?.id==='xiaomi,be10000';const hwtype"),
        ("_('Country Code'));o.wifiNetwork=radioNet;",
         """_('Country Code'), be10000 ? _('The country code applies to all wireless radios.') : null);o.wifiNetwork=radioNet;
if (be10000) {
	const radios = () => uci.sections('wireless', 'wifi-device');
	o.cfgvalue = () => radios().filter(radio => radio.country).at(-1)?.country ?? '';
	o.write = (_, value) => radios().forEach(radio => uci.set('wireless', radio['.name'], 'country', value || null));
	o.remove = function() { return this.write(null, ''); };
}"""),
        ("o.value('adhoc',_('Ad-Hoc'));", "if(!be10000)o.value('adhoc',_('Ad-Hoc'));"),
        ("mode.value('ahdemo',_('Pseudo Ad-Hoc (ahdemo)'));",
         "if(!be10000)mode.value('ahdemo',_('Pseudo Ad-Hoc (ahdemo)'));"),
        ("E('div',{'class':'right'},E('button',{'class':'cbi-button cbi-button-action important',"
         "'click':ui.createHandlerFn(this,'handleJoin',radioDev,res)},_('Join Network')))",
         "E('div',{'class':'right'},res.mode==='Ad-Hoc'?[]:E('button',"
         "{'class':'cbi-button cbi-button-action important','click':ui.createHandlerFn(this,'handleJoin',radioDev,res)},"
         "_('Join Network')))"),
        ("'rts',_('RTS/CTS Threshold'));o.datatype='uinteger';",
         "'rts',_('RTS/CTS Threshold'));o.datatype=be10000?'range(0,2347)':'uinteger';"),
        ("for(let p of pwrlist)\nthis.value(p.dbm,",
         "for(let p of pwrlist.filter(p=>p.dbm>0))\nthis.value(p.dbm,"),
        ("o.rmempty=true;o=ss.taboption('advanced',form.Value,'beacon_int'",
         "o.rmempty=true;if(be10000)o.depends({'_freq':/^(?:HT|HE|EHT)40,2g,/});"
         "o=ss.taboption('advanced',form.Value,'beacon_int'"),
        ("'rxldpc',_('Rx LDPC'),_('Low-Density Parity-Check'));o.default='1';",
         "'rxldpc',be10000?_('VHT receive LDPC'):_('Rx LDPC'),_('Low-Density Parity-Check'));"
         r"o.default='1';if(be10000)o.depends({'_freq':/^(?:VHT|HE|EHT)\d+,5g,/});"),
        ("'ldpc',_('Tx LDPC'));o.depends({'rxldpc':'1'});",
         "'ldpc',be10000?_('HT receive LDPC'):_('Tx LDPC'));"
         r"if(be10000)o.depends({'_freq':/^(?:HT|VHT|HE|EHT)\d+,/});else o.depends({'rxldpc':'1'});"),
    ):
        source = replace(source, old, new)
    start = source.index("o=ss.taboption('advanced',form.Value,'distance'")
    end = source.index("o=ss.taboption('advanced',form.Value,'rts'", start)
    source = source[:start] + 'if(!be10000){' + source[start:end] + '}' + source[end:]
    path.write_text(source)


def patch_mac80211(path):
    source = path.read_text()
    for old, new in (
        ('\tlog(`Configuring \'${phy}\' distance: ${config.distance}`);\n', ''),
        ('\tsystem(`iw phy ${phy} set distance ${config.distance} >/dev/null 2>&1`);\n', ''),
        ('''\tif (config.txpower != null)
		config.txpower = 'fixed ' + config.txpower + '00';
	else
		config.txpower = 'auto';

''', ''),
        ('\tsystem(`iw phy ${phy} set txpower ${config.txpower}`);\n', ''),
        ('\tnetifd.set_up();', '''\tsystem(["/usr/libexec/xwrt-radio-txpower", "--radio", data.phy, `${data.config.radio}`]);
	netifd.set_up();'''),
        ('\tif (config.frag)\n\t\tsystem(`iw phy ${phy} set frag ${config.frag}`);\n', ''),
        ('\tif (config.rts)\n\t\tsystem(`iw phy ${phy} set rts ${config.rts}`);',
         '\tlet rts = config.rts ?? "off";\n'
         '\tlet radio = config.radio != null ? ` radio ${config.radio}` : "";\n'
         '\tsystem(`iw phy ${phy} set rts ${rts}${radio}`);'),
        ('\t\tlet mode = v.config.mode;\n', '''\t\tlet mode = v.config.mode;
		if (mode in [ 'adhoc', 'ahdemo' ]) {
			log(`Unsupported wireless mode ${mode} in ${k}`);
			continue;
		}
'''),
    ):
        source = replace(source, old, new)
    path.write_text(source)


def patch_ethernet(root):
    interfaces = root / STATIC / 'view/network/interfaces.js'
    source = interfaces.read_text()
    source = replace(source,
        'if(!phy_links||phy_links.length===0)\nphy_links=phyLinkSpeeds;',
        '''const be10000Speeds = {
		wan: [10, 100, 1000, 2500], lan2: [10, 100, 1000, 2500],
		lan3: [10, 100, 1000, 2500], lan4: [10, 100, 1000, 2500],
		lan10g: [100, 1000, 2500, 5000, 10000], sfp: []
	}[devName];
	if (be10000Speeds)
		phy_links = linkSupported?.length ? linkSupported : be10000Speeds.map(speed => `${speed}baseT-F`);
	else if (!phy_links.length)
		phy_links = phyLinkSpeeds;''')
    interfaces.write_text(source)

    tools = root / STATIC / 'tools/network.js'
    source = tools.read_text()
    old = "o.value('0',_('Half duplex'));let devicePhySpeeds"
    source = replace(source, old,
        "const physicalPort=['wan','lan2','lan3','lan4','lan10g','sfp'].includes(devname);"
        "if(!physicalPort||phyLinkSpeeds.some(link=>link.duplex==='half'))"
        "o.value('0',_('Half duplex'));let devicePhySpeeds")
    old = "this.replaceOption(s,'devgeneral',form.Value,'speed',_('Speed'),"
    source = replace(source, old,
        "this.replaceOption(s,'devgeneral',physicalPort?form.ListValue:form.Value,'speed',_('Speed'),")
    tools.write_text(source)


def build_adguardhome(root, archive, work, apk):
    with archive.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == ADGUARDHOME_SHA256,
                'Unexpected AdGuard Home archive')
    payload = work / 'adguardhome'
    stage_adguardhome(archive, payload)
    members = root / 'lib/apk/packages/adguardhome.list'
    paths = sorted(f'/{path.relative_to(payload)}' for path in payload.rglob('*') if path.is_file())
    require(paths == sorted(members.read_text().splitlines()), 'Unexpected AdGuard Home package layout')
    (payload / members.relative_to(root).parent).mkdir(parents=True)
    payload_members = payload / members.relative_to(root)
    shutil.copyfile(members, payload_members)
    payload_members.chmod(0o644)
    # APK includes file metadata in its package digest, which is stored in
    # the installed database and contributes to the ROM ID.
    for path in (payload, *payload.rglob('*')):
        os.chown(path, 0, 0)
        if path.is_dir():
            path.chmod(0o755)
        os.utime(path, (0, 0))
    package = work / f'adguardhome-{ADGUARDHOME_VERSION}.apk'
    subprocess.run([apk, 'mkpkg', '--files', payload, '--output', package, '--xattrs=no',
                    '--info', 'name:adguardhome', '--info', f'version:{ADGUARDHOME_VERSION}',
                    '--info', 'arch:aarch64_cortex-a53', '--info', 'description:AdGuard Home',
                    '--info', 'license:GPL-3.0-only', '--info', 'depends:ca-bundle libc luci-lua-runtime',
                    '--info', 'provides:adguardhome-any'], check=True)
    return package


def install_packages(root, original, package_dir, apk, work, updates, tls_updates):
    packages = [package_dir / f'{name}-{RADIO_VERSION}.apk' for name in RADIO_PACKAGES]
    require(all(package.is_file() for package in packages), 'Missing rebuilt r83 radio packages')
    expected = original.copy()
    for name in RADIO_PACKAGES:
        require(original[name] == '6.18.68.7.2-r82', f'Unexpected R17 {name} version')
        expected[name] = RADIO_VERSION
    if updates:
        require(original['adguardhome'] == '1.0.2-r1', 'Unexpected R17 AdGuard Home version')
        packages.append(build_adguardhome(root, updates / 'AdGuardHome_linux_arm64.tar.gz', work, apk))
        expected['adguardhome'] = ADGUARDHOME_VERSION
        update_packages = BUILD3_PACKAGES | (BUILD4_TLS_PACKAGES if tls_updates else {})
        for name, (version, checksum) in update_packages.items():
            require(name in original, f'{name} is missing from R17')
            directory = tls_updates if tls_updates and name in BUILD4_TLS_PACKAGES else updates
            package = directory / f'{name}-{version}.apk'
            with package.open('rb') as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest() == checksum,
                        f'Unexpected input APK: {package.name}')
            packages.append(package)
            expected[name] = version

    world = root / 'etc/apk/world'
    original_world = world.read_text()
    require(all(name in original_world.splitlines() for name in RADIO_PACKAGES), 'Unexpected radio APK pins')
    lock = root / 'lib/apk/db/lock'
    had_lock = lock.exists()
    subprocess.run([apk, '--root', root, '--repositories-file', '/dev/null', '--no-network',
                    '--cache=no', '--logfile=no', '--allow-untrusted', '--force-non-repository', 'add', '--scripts=no',
                    '--commit-hooks=no', '--force-reinstall', *packages], check=True)
    if not had_lock:
        lock.unlink(missing_ok=True)
    require(installed_packages(root) == expected, 'Unexpected package versions after APK installation')
    world.write_text(original_world)

    for record in (root / 'lib/apk/db/installed').read_text().strip().split('\n\n'):
        fields = dict(line.split(':', 1) for line in record.splitlines() if line[:2] in {'P:', 'D:'})
        if fields.get('P', '').startswith('kmod-'):
            require(f"kernel={expected['kernel']}" in fields.get('D', '').split(),
                    f"Wrong kernel ABI for {fields['P']}")
    return expected


def repack(base, stock, work, build, po2lmo, package_dir, apk, updates, tls_updates):
    work.mkdir()
    unpack(base, BASE_SHA, TAR_BOARD, work / 'input')
    root = work / 'root'
    subprocess.run(['unsquashfs', '-no-progress', '-processors', '6', '-d', root, work / 'input/root'], check=True)
    original = installed_packages(root)
    require((root / 'etc/xwrt-ota-revision').read_text() == '17\n', 'Expected OTA revision 17')
    require((root / 'etc/xwrt-ota-build').read_text() == '3\n', 'Expected OTA build 3')
    for name in ('etc/openwrt_release', 'usr/lib/os-release'):
        path = root / name
        source = path.read_text()
        require(OLD in source, f'Wrong version in {name}')
        path.write_text(source.replace(OLD, VERSION).replace(OLD.lower(), VERSION.lower()))
    (root / 'etc/xwrt-ota-revision').write_text(f'{REVISION}\n')
    (root / 'etc/xwrt-ota-build').write_text(f'{build}\n')
    expected = install_packages(root, original, package_dir, apk, work, updates, tls_updates)
    scratch = work / 'stock'
    scratch.mkdir()
    board = root / 'lib/firmware/ath12k/QCN9274/hw2.0/board-2.bin'
    board.write_bytes(build_stock_board(board.read_bytes(), stock_records(stock, scratch)))
    for name in (
        f'{STATIC}/xwrt/channels.js', f'{STATIC}/view/system/led-trigger/netdev.js',
        'usr/libexec/xwrt-radio-txpower', 'etc/hotplug.d/net/10-xwrt-radio-txpower',
    ):
        dest = root / name
        shutil.copyfile(SRC / 'be10000/product-root' / name, dest)
        dest.chmod(0o755 if name.startswith('usr/libexec/') else 0o644)
    if build >= 3:
        name = 'lib/functions/xwrt-extroot-upgrade.sh'
        shutil.copyfile(SRC / 'be10000/product-root' / name, root / name)
    acl = root / 'usr/share/rpcd/acl.d/luci-mod-system.json'
    data = json.loads(acl.read_text())
    data['luci-mod-system-config']['read']['ubus']['network.device'] = ['status']
    acl.write_text(json.dumps(data, indent='\t') + '\n')
    patch_wireless(root / STATIC / 'view/network/wireless.js')
    patch_mac80211(root / 'lib/netifd/wireless/mac80211.sh')
    patch_ethernet(root)
    subprocess.run([po2lmo, Path(__file__).with_name('wifi.ru.po'),
                    root / 'usr/lib/lua/luci/i18n/xwrt-wifi.ru.lmo'], check=True)
    require(installed_packages(root) == expected, 'The repack changed unexpected package versions')
    write_build_id(root)
    (work / 'packages.manifest').write_text(''.join(f'{name} - {version}\n' for name, version in sorted(expected.items())))
    subprocess.run(['mksquashfs', root, work / 'root.squashfs', '-noappend', '-comp', 'xz',
                    '-b', '262144', '-no-xattrs', '-processors', '6', '-no-progress'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'stock', 'work'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--build', type=int, default=1)
    parser.add_argument('--po2lmo', default='po2lmo')
    parser.add_argument('--packages', type=Path, required=True)
    parser.add_argument('--apk', default='apk')
    parser.add_argument('--updates', type=Path, help='Pinned AdGuard Home archive and OpenWrt APKs for R18 build 3')
    parser.add_argument('--tls-updates', type=Path, help='Pinned coordinated TLS APKs for R18 build 4')
    args = parser.parse_args()
    if not 1 <= args.build <= 999999:
        parser.error('Invalid OTA build')
    if (args.build >= 3) != bool(args.updates):
        parser.error('--updates is available for R18 build 3 and later, where it is required')
    if (args.build >= 4) != bool(args.tls_updates):
        parser.error('--tls-updates is required for R18 build 4 and later')
    repack(args.base, args.stock, args.work, args.build, args.po2lmo, args.packages, args.apk, args.updates, args.tls_updates)
