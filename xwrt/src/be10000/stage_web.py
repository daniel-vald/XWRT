#!/usr/bin/env python3
"""Transfer the R26.12.13 WebUI changes to the pinned official feeds."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import home_luci
from home_luci import BOOTSTRAP

LUCI = "fde109ce2468b20797ed672bfbc08a52a95dfd29"
LUCI_BASE_VERSION = "26.346.30352~d257dca"
PACKAGES = "5da34d372f07ac6e179cbc9326764be057f2091c"


def replace(path, changes):
    text = path.read_text()
    for before, after in changes:
        if text.count(before) != 1:
            raise ValueError(f"{path}: expected one occurrence of {before!r}")
        text = text.replace(before, after)
    path.write_text(text)


def stage_luci(tree):
    luci = tree / "feeds/luci"
    bootstrap = luci / "themes/luci-theme-bootstrap"
    header = bootstrap / "ucode/template/themes/bootstrap/header.ut"
    header.write_bytes(home_luci.customize(home_luci.BOOTSTRAP_HEADER, header.read_bytes()))
    footer = bootstrap / "ucode/template/themes/bootstrap/footer.ut"
    replace(footer, [("{{ version.distrevision }})</a>", "{{ version.distrevision }})</a> · DV")])
    base = luci / "modules/luci-base/root/usr/share/luci/menu.d/luci-base.json"
    base.write_bytes(home_luci.customize("usr/share/luci/menu.d/luci-base.json", base.read_bytes()))
    stage_resource_version(luci / "modules/luci-base/ucode/template/header.ut")
    ui = luci / "modules/luci-base/htdocs/luci-static/resources/ui.js"
    replace(ui, [
        ("\t\tif (this.menu == null)\n\t\t\tthis.menu = session.getLocalData('menu');\n\n", ""),
        ("\t\t\t\tsession.setLocalData('menu', this.menu);\n", ""),
        ("\t\tsession.setLocalData('menu', null);", "\t\tthis.menu = null;\n\t\tsession.setLocalData('menu', null);"),
    ])
    for patch in ("luci-rpc-close-ubus.patch", "luci-autowan.patch"):
        subprocess.run(["patch", "-p1", "--fuzz=0", "-i", HERE / patch], cwd=luci, check=True)
    ttyd = luci / "applications/luci-app-ttyd"
    ttyd_menu = ttyd / "root/usr/share/luci/menu.d/luci-app-ttyd.json"
    text = ttyd_menu.read_bytes().replace(b"admin/services/ttyd", b"admin/system/ttyd")
    routes = json.loads(home_luci.customize("usr/share/luci/menu.d/luci-app-ttyd.json", text))
    del routes["admin/system/ttyd/config"]
    ttyd_menu.write_text(json.dumps(routes, ensure_ascii=False, indent=2) + "\n")
    term = ttyd / "htdocs/luci-static/resources/view/ttyd/term.js"
    text = term.read_text()
    start, end = text.index("\t\tvar port"), text.index("\t\treturn E('iframe'")
    disabled = (
        "\t\tif (uci.get('ttyd', 'webui', 'enable') !== '1')\n"
        "\t\t\treturn E('p', {}, 'Терминал выключен.');\n"
    )
    term.write_text((text[:start] + disabled + text[end:]).replace(
        "url || ((ssl === '1' ? 'https' : 'http') + '://' + window.location.hostname + ':' + port)",
        "'/cgi-bin/luci/admin/system/ttyd/console/'",
    ))


def stage_resource_version(header):
    replace(header, [
        ("include(`themes/${theme}/header`);",
         """import { readfile as read_release_file } from 'fs';
	const build_id = trim(read_release_file('/etc/xwrt-build-id') ?? '');
	const build_cache = match(build_id, /^[0-9a-f]{64}$/) ? substr(build_id, 0, 12) : 'base';
	const live_cache = trim(read_release_file('/etc/xwrt-luci-cache-key') ?? '');
	const release_cache = match(live_cache, /^[0-9a-f]{12}$/) ? build_cache + '-' + live_cache : build_cache;
	include(`themes/${theme}/header`);"""),
        ("-{{ pkgs_update_time }}\"></script>",
         "-{{ pkgs_update_time }}-{{ release_cache }}\"></script>"),
    ])


def stage_ports(includes):
    ports = includes / "29_ports.js"
    replace(ports, [
        ("const callNetworkDeviceStatus = rpc.declare({",
         """const callSystemBoard = rpc.declare({ object: 'system', method: 'board' });

const callNetworkDeviceStatus = rpc.declare({"""),
        ("\t\t\t\tdata.push(pseMap);\n\t\t\t\treturn data;",
         "\t\t\t\tdata.push(pseMap);\n\t\t\t\treturn L.resolveDefault(callSystemBoard(), {}).then(info => [...data, info]);"),
        ("\t\tknown_ports.sort(function(a, b) {\n\t\t\treturn L.naturalCompare(a.device, b.device);\n\t\t});",
         """\t\tconst model = data[6]?.board_name || board.model?.id;
		const xwrtPorts = model === 'xiaomi,be10000'
			? new Map([ ['wan', '1'], ['lan2', '2'], ['lan3', '3'],
				['lan4', '4'], ['lan10g', '5 · 10GE'], ['sfp', '6 · 10G SFP+'] ])
			: null;

		if (xwrtPorts) {
			known_ports = Array.from(xwrtPorts.keys(), device =>
				known_ports.find(port => port.device === device) ??
				{ device, netdev: network.instantiateDevice(device) });
		} else {
			known_ports.sort((a, b) => L.naturalCompare(a.device, b.device));
		}"""),
        ("'style': 'display:grid;grid-template-columns:repeat(auto-fit, minmax(70px, 1fr));margin-bottom:1em'",
         """'style': xwrtPorts
			? 'display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,96px),1fr));gap:.5em;width:100%;margin-bottom:1em'
			: 'display:grid;grid-template-columns:repeat(auto-fit, minmax(70px, 1fr));margin-bottom:1em'"""),
        ("[ port.netdev.getName() ])",
         "[ xwrtPorts?.get(port.device) ?? port.netdev.getName() ])"),
        ("'style': 'margin:.25em;min-width:70px;max-width:100px'",
         """'style': xwrtPorts ? 'margin:0;min-width:0;max-width:none'
					: 'margin:.25em;min-width:70px;max-width:100px'"""),
    ])
    ports.rename(includes / "29_xwrt_ports.js")
    stage_port_roles(includes / "29_xwrt_ports.js")


def stage_port_roles(ports):
    replace(ports, [
        ("const callSystemBoard = rpc.declare({ object: 'system', method: 'board' });",
         """const callSystemBoard = rpc.declare({ object: 'system', method: 'board' });
const callPortInterfaces = rpc.declare({
	object: 'network.interface',
	method: 'dump',
	expect: { interface: [] }
});"""),
        ("return L.resolveDefault(callSystemBoard(), {}).then(info => [...data, info]);",
         """return Promise.all([
					L.resolveDefault(callSystemBoard(), {}),
					L.resolveDefault(callPortInterfaces(), [])
				]).then(([info, interfaces]) => {
					if ((info.board_name || board.model?.id) !== 'xiaomi,be10000')
						return [...data, info];
					const wan = interfaces.find(iface => iface.interface === 'wan');
					const lan = interfaces.find(iface => iface.interface === 'lan');
					return L.resolveDefault(callNetworkDeviceStatus(lan?.device || 'br-lan'), {}).then(
						bridge => [...data, info, wan?.device, new Set(bridge['bridge-members'] ?? []), lan?.device]);
				});"""),
        ("const pmap = port_map[port.netdev.getName()];",
         """const autoWan = uci.get('network', 'wan', 'xwrt_autowan') === '1';
			let pmap = port_map[port.netdev.getName()];
			let role;
			if (xwrtPorts) {
				if (port.device === data[7])
					role = 'wan';
				else if (data[8]?.has(port.device) || (autoWan && !carrier))
					role = 'lan';
				if (role) {
					pmap = {
						networks: data[3].filter(net => net.getName() === role),
						zones: data[2].filter(zone => zone.getNetworks().includes(role)),
						device: role === 'wan' ? port.netdev : network.instantiateDevice(data[9] || 'br-lan')
					};
				}
			}"""),
        ("function renderNetworkBadge(network, zonename) {\n\tconst l3dev = network.getDevice();",
         "function renderNetworkBadge(network, zonename, currentDevice) {\n\tconst l3dev = currentDevice || network.getDevice();"),
        ("renderNetworkBadge(pmn, zmap[pmn.getName()])", "renderNetworkBadge(pmn, zmap[pmn.getName()], pmap?.device)"),
        ("'class': 'ifacebox-head cbi-tooltip-container', 'style': 'display:flex'",
         """'class': 'ifacebox-head cbi-tooltip-container', 'style': xwrtPorts
					? 'display:block;text-align:center;padding:2px 0 3px;border:0;border-radius:0;cursor:help;' +
						(carrier && role ? firewall.getZoneColorStyle(pzones[0]) : '')
					: 'display:flex'"""),
        ("E([], pzones.map(function(zone) {",
         """xwrtPorts ? E('strong', carrier && role ? role : '\u00a0') : E([], pzones.map(function(zone) {"""),
        ("formatSpeed(carrier, speed, duplex)\n\t\t\t\t]),",
         """xwrtPorts && !carrier
						? (/^ru(?:-|$)/i.test(document.documentElement.lang) ? 'Не подключен' : _('Not connected'))
						: formatSpeed(carrier, speed, duplex)
				]),"""),
    ])


def stage_wan_label(view):
    replace(view, [
        ("'require ui';", "'require ui';\n'require uci';"),
        ("_('Device'), dev ? dev.getI18n() : '-',",
         """_('Device'), dev && ifc.getName() === 'wan' && uci.get('network', 'wan', 'xwrt_autowan') != null
					? '%s: "%s"'.format(dev.getTypeI18n(), ifc.getName())
					: dev ? dev.getI18n() : '-',"""),
        ("\t\t\tcallOdhcp6cStats(),", "\t\t\tcallOdhcp6cStats(),\n\t\t\tuci.load('network'),"),
    ])
    stage_network_grid(view)


def stage_network_grid(view):
    replace(view, [
        ("\treturn E('div', { class: 'ifacebox' }, [",
         """\tconst badge = renderBadge(
		L.resource('icons/%s.svg').format(dev ? dev.getType() : 'ethernet_disabled'), null,
		_('Device'), dev && ifc.getName() === 'wan' && uci.get('network', 'wan', 'xwrt_autowan') != null
			? '%s: "%s"'.format(dev.getTypeI18n(), ifc.getName())
			: dev ? dev.getI18n() : '-',
		_('MAC address'), dev ? dev.getMAC() : ''
	);
	badge.style.minWidth = '0';

	return E('div', {
		class: 'ifacebox',
		style: 'margin:0;min-width:0;white-space:normal;overflow-wrap:anywhere',
	}, ["""),
        ("""\t\t\tE('div', {}, renderBadge(
				L.resource('icons/%s.svg').format(dev ? dev.getType() : 'ethernet_disabled'), null,
				_('Device'), dev && ifc.getName() === 'wan' && uci.get('network', 'wan', 'xwrt_autowan') != null
					? '%s: "%s"'.format(dev.getTypeI18n(), ifc.getName())
					: dev ? dev.getI18n() : '-',
				_('MAC address'), dev ? dev.getMAC() : '')
			)""", "\t\t\tE('div', {}, badge)"),
        ("const netstatus = E('div', { 'class': 'network-status-table' });",
         """const netstatus = E('div', {
			class: 'network-status-table',
			style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,10rem),1fr));gap:.5em;width:100%',
		});"""),
    ])


def stage_overview(luci):
    module = luci / "modules/luci-mod-status"
    replace(module / "ucode/template/admin_status/index.ut", [
        ("<h2 name=\"content\">{{ _('Status') }}</h2>\n", ""),
    ])
    status = module / "htdocs/luci-static/resources/view/status"
    includes = status / "include"
    replace(includes / "10_system.js", [
        ("'require uci';", "'require uci';\n'require xwrt.acceleration as acceleration';"),
        ("uci.load('system')\n", "uci.load('system'),\n\t\t\tacceleration.load()\n"),
        ("_('Load Average')", "_('CPU load (1, 5, 15 minutes)')"),
        ("\t\tvar table = E('table'",
         "\t\tfields.push(...acceleration.overviewRows(data[5]).flat());\n\n\t\tvar table = E('table'"),
    ])
    stage_ports(includes)
    stage_wan_label(includes / "30_network.js")
    replace(status / "index.js", [
        ("\t\t\tif (includes[i].hide && !first_load) {",
         "\t\t\tif (includes[i].hide && !first_load && !includes[i].trackVisibility) {"),
        ("\t\t\t\tif (includes[i].hide && !first_load)",
         "\t\t\t\tif (includes[i].hide && !first_load && !includes[i].trackVisibility)"),
        ("\t\t\t\tif (content != null) {",
         """\t\t\t\tif (content == null && includes[i].trackVisibility) {
					containers[i].parentNode.style.display = 'none';
					continue;
				}

				if (content != null) {"""),
    ])
    upnp = luci / "applications/luci-app-upnp"
    replace(upnp / "htdocs/luci-static/resources/view/status/include/80_upnp.js", [
        ("\tload: function() {\n\t\treturn Promise.all([\n\t\t\tcallUpnpGetStatus(),\n\t\t]);\n\t},",
         "\ttrackVisibility: true,\n\n\tload: function() {\n\t\treturn L.resolveDefault(callUpnpGetStatus(), null);\n\t},"),
        ("\trender: function(data) {", "\trender: function(data) {\n\t\tif (!data?.running)\n\t\t\treturn null;\n"),
        ("Array.isArray(data[0].rules) ? data[0].rules : []", "Array.isArray(data.rules) ? data.rules : []"),
    ])
    replace(upnp / "root/usr/share/rpcd/ucode/luci.upnp", [
        ("\t\t\tconst rules = [];",
         """\t\t\tconst status = ubus.call('service', 'list', { name: 'miniupnpd' });
			let running = false;

			for (let name, instance in status?.miniupnpd?.instances ?? {}) {
				if (instance.running == true) {
					running = true;
					break;
				}
			}

			if (!running)
				return { running, rules: [] };

			const rules = [];"""),
        ("req.reply({ rules });", "req.reply({ running, rules });"),
    ])


def stage_wireless(luci):
    wireless = luci / "modules/luci-mod-network/htdocs/luci-static/resources/view/network/wireless.js"
    replace(wireless, [
        ("var CBIWifiFrequencyValue = form.Value.extend({",
         """const callBoardJSON = rpc.declare({ object: 'luci-rpc', method: 'getBoardJSON' });

var CBIWifiFrequencyValue = form.Value.extend({"""),
        ("\t\t\tthis.callFrequencyList(section_id)\n",
         "\t\t\tthis.callFrequencyList(section_id),\n\t\t\tL.resolveDefault(callBoardJSON(), {})\n"),
        ("\t\t\tconst freqlist = data[1];",
         """\t\t\tconst freqlist = data[1];
			const board = data[2];
			const phy = uci.get('wireless', section_id, 'phy');
			const index = uci.get('wireless', section_id, 'radio');
			const phyInfo = board.model?.id === 'xiaomi,be10000' ? board.wlan?.[phy]?.info : null;
			const radio = phyInfo?.radios?.find(radio => String(radio.index) === index);
			const ranges = radio?.freq_ranges ?? [];
			const radioBands = Object.keys(radio?.bands ?? {});
			const radioModes = radioBands.flatMap(band => phyInfo.bands[band]?.modes ?? []);
			const allowsProtocol = protocol => !radio || radioBands.some(band => phyInfo.bands[band]?.[protocol]);
			const allowsMode = (mode, width) => !radio || (radioModes.includes(mode + width) &&
				(!ranges.length || ranges.some(([low, high]) => high - low >= width * 1000)));

			if (radio) {
				for (const band of Object.keys(this.channels)) {
					if (!radioBands.includes(band.toUpperCase()))
						this.channels[band] = [];
				}
			}"""),
        ("\t\t\t\tif (!freq.band)\n\t\t\t\t\treturn;",
         """\t\t\t\tif (!freq.band || (radio && !radioBands.includes(`${freq.band}G`)) ||
					(ranges.length && !ranges.some(([low, high]) =>
						freq.mhz * 1000 >= low + 10000 && freq.mhz * 1000 <= high - 10000)))
					return;"""),
        ("available: hwmodelist.n }", "available: hwmodelist.n && allowsProtocol('ht') }"),
        ("&& hwmodelist.ac }", "&& hwmodelist.ac && allowsProtocol('vht') }"),
        ("&& hwmodelist.ax }", "&& hwmodelist.ax && allowsProtocol('he') }"),
        ("&& hwmodelist.be }", "&& hwmodelist.be && allowsProtocol('eht') }"),
        ("'5g', '5 GHz', { available: true }",
         "'5g', '5 GHz', { available: !radio || radioBands.includes('5G') }"),
        ("const no_outdoor = channels[(chan.selectedIndex*3)+2].no_outdoor;",
         """const channelIndex = channels.findIndex((value, i) => i % 3 === 0 && String(value) === chan.value);
		const no_outdoor = channelIndex >= 0 && channels[channelIndex + 2].no_outdoor;"""),
        *[(f"available: htmodelist.{mode}{width} }}",
           f"available: htmodelist.{mode}{width} && allowsMode('{mode}', {width}) }}")
          for mode, widths in (("HT", (20, 40)), ("VHT", (20, 40, 80, 160)),
                               ("HE", (20, 40, 80, 160)), ("EHT", (20, 40, 80, 160, 320)))
          for width in widths],
    ])


def stage(tree):
    luci = tree / "feeds/luci"
    packages = tree / "feeds/packages"
    for feed, revision in ((luci, LUCI), (packages, PACKAGES)):
        if (feed / ".xwrt-revision").read_text().strip() != revision:
            raise ValueError(f"Unexpected source revision: {feed}")
    stage_luci(tree)
    replace(luci / "libs/rpcd-mod-luci/src/luci.c", [
        ('\t\tblobmsg_add_u32(&req, "limit", n);',
         '''\t\tblobmsg_add_u32(&req, "limit", n);
\t\tblobmsg_add_string(&req, "server", "127.0.0.1");
\t\tblobmsg_add_u16(&req, "port", 1053);'''),
    ])

    bootstrap = luci / "themes/luci-theme-bootstrap"
    menu = bootstrap / "htdocs" / BOOTSTRAP.removeprefix("www/")
    tab_attrs = ", ...serviceTab(url, child.name)"
    replace(menu, [
        ("'href': L.url(url, child.name) }", "'href': L.url(url, child.name)" + tab_attrs + " }"),
        ("'href': linkurl }", "'href': linkurl" + tab_attrs + " }"),
    ])
    renderer = "return baseclass.extend({"
    service_tab = r'''
function serviceTab(parent, name) {
	const route = (parent + '/' + name).replace(/^\/+/, '');
	if (route === 'admin/services/adguardhome')
		return { target: '_blank', rel: 'noopener noreferrer' };
	return {};
}

'''
    replace(menu, [(renderer, service_tab.lstrip() + renderer)])
    footer = bootstrap / "ucode/template/themes/bootstrap/footer.ut"
    footer_source = HERE.parent / "console/root/usr/share/ucode/luci/template/themes/bootstrap/footer.ut"
    footer.write_bytes(footer_source.read_bytes())
    replace(luci / "luci.mk", [
        ('LUCI_VERSION="$(PKG_SRC_VERSION)" LUCI_GITBRANCH="$(PKG_GITBRANCH)"',
         f'LUCI_VERSION="{LUCI_BASE_VERSION}" LUCI_GITBRANCH="LuCI"'),
    ])

    ddns = luci / "applications/luci-app-ddns/root/usr/share/luci/menu.d/luci-app-ddns.json"
    data = json.loads(ddns.read_text())
    data["admin/services/ddns"]["title"] = "DDNS"
    ddns.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    system_menu = luci / "modules/luci-mod-system/root/usr/share/luci/menu.d/luci-mod-system.json"
    menu = json.loads(system_menu.read_text())
    menu["admin/system/plugins"]["depends"]["fs"] = {
        "/www/luci-static/resources/view/plugins": "directory"
    }
    system_menu.write_text(json.dumps(menu, ensure_ascii=False, indent="\t") + "\n")
    status_includes = "htdocs/luci-static/resources/view/status/include"
    ddns_overview = luci / "applications/luci-app-ddns" / status_includes / "70_ddns.js"
    ddns_overview.unlink()
    stage_overview(luci)
    stage_wireless(luci)

    stage_overview_translation(luci / "modules/luci-base/po/ru/base.po")


def stage_overview_translation(translation):
    base = translation.read_text()
    extra = (HERE / "acceleration.ru.po").read_text().strip().split("\n\n")
    additions = [message for message in extra if message.splitlines()[0] not in base.splitlines()]
    if additions:
        translation.write_text(base.rstrip() + "\n\n" + "\n\n".join(additions) + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openwrt", type=Path)
    stage(parser.parse_args().openwrt)
