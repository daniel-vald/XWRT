#!/usr/bin/env python3
"""Rebuild the signed XWRT R17/3 public ROM with the R18 board and LuCI changes."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

SRC = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(SRC), str(SRC / 'be10000'), str(SRC / 'k6.18.68')]
from build_base import TAR_BOARD, require, unpack
from stock_bdf import build_stock_board, stock_records
from update_rom import installed_packages, write_build_id

BASE_SHA = '405d19c5a5857697a1275875a20bd5c4369db0938bcda1b38428da7b3ed1ca20'
OLD = '26.12.20_XR10000'
VERSION = '26.12.22_XR10000'
REVISION = 18
STATIC = 'www/luci-static/resources'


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


def repack(base, stock, work, build, po2lmo):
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
    scratch = work / 'stock'
    scratch.mkdir()
    board = root / 'lib/firmware/ath12k/QCN9274/hw2.0/board-2.bin'
    board.write_bytes(build_stock_board(board.read_bytes(), stock_records(stock, scratch)))
    channels = f'{STATIC}/xwrt/channels.js'
    shutil.copyfile(SRC / 'be10000/product-root' / channels, root / channels)
    patch_wireless(root / STATIC / 'view/network/wireless.js')
    patch_mac80211(root / 'lib/netifd/wireless/mac80211.sh')
    patch_ethernet(root)
    subprocess.run([po2lmo, Path(__file__).with_name('wifi.ru.po'),
                    root / 'usr/lib/lua/luci/i18n/xwrt-wifi.ru.lmo'], check=True)
    require(installed_packages(root) == original, 'The repack changed the package versions')
    write_build_id(root)
    (work / 'packages.manifest').write_text(''.join(f'{name} - {version}\n' for name, version in sorted(original.items())))
    subprocess.run(['mksquashfs', root, work / 'root.squashfs', '-noappend', '-comp', 'xz',
                    '-b', '262144', '-no-xattrs', '-processors', '6', '-no-progress'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'stock', 'work'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--build', type=int, default=1)
    parser.add_argument('--po2lmo', default='po2lmo')
    args = parser.parse_args()
    if not 1 <= args.build <= 999999:
        parser.error('Invalid OTA build')
    repack(args.base, args.stock, args.work, args.build, args.po2lmo)
