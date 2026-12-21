'use strict';
'require baseclass';
'require form';
'require rpc';
'require uci';

const ports = {
	wan: '1',
	lan2: '2',
	lan3: '3',
	lan4: '4',
	lan10g: '5 · 10GE',
	sfp: '6 · 10G SFP+'
};
const names = Object.keys(ports);
const readStatus = rpc.declare({ object: 'xwrt.autowan', method: 'status' });
const board = rpc.declare({ object: 'system', method: 'board' });

function label(port) {
	return _('Port %s (%s)').format(ports[port], port);
}

function managedBridge(wan, bridge) {
	if (bridge.vlan_filtering === '1' ||
	    uci.sections('network', 'bridge-vlan').some(v => v.device === 'br-lan'))
		return false;

	const physical = value => typeof value === 'string' &&
		names.some(name => value === name || value.startsWith(name + '.'));
	if (uci.sections('network', 'device').some(d => d.name !== 'br-lan' &&
	    !(d['.name'] === 'xwrt_manual_wan' && d.xwrt_managed === '1') &&
	    (physical(d.name) || physical(d.ifname) || L.toArray(d.ports).some(physical))))
		return false;
	if (uci.sections('network', 'interface').some(i =>
	    !['wan', 'wan6', 'lan'].includes(i['.name']) && physical(i.device)))
		return false;

	const wan6 = uci.get('network', 'wan6', 'device');
	if (wan6 && wan6 !== '@wan' && wan6 !== wan.device)
		return false;

	const members = L.toArray(bridge.ports);
	if (wan.xwrt_autowan === '1')
		return !wan.device && bridge.xwrt_autowan === '1' && members.length === 0;
	return names.includes(wan.device) && members.length === names.length - 1 &&
		names.every(name => name === wan.device || members.includes(name));
}

function add(s, proto) {
	if (s.section !== 'wan' || uci.get('network', 'lan', 'device') !== 'br-lan')
		return false;
	const wan = uci.get('network', 'wan');
	const bridge = uci.sections('network', 'device').find(d => d.type === 'bridge' && d.name === 'br-lan');
	if (!bridge || !managedBridge(wan, bridge))
		return false;

	const o = s.taboption('general', form.ListValue, '_xwrt_wan_port', _('WAN port'),
		_('Automatic mode checks the Ethernet link for DHCP or PPPoE using the configured WAN protocol. The other connected ports join LAN.'));
	o.modalonly = true;
	o.rmempty = false;
	o.value('auto', _('Automatic'));
	for (const port of names)
		o.value(port, label(port));

	o.cfgvalue = () => wan.xwrt_autowan === '1' ? 'auto' : wan.device;
	o.validate = (sid, value) => {
		const selected = s.map.lookupOption('proto', sid)?.[0]?.formvalue(sid) || proto;
		return value !== 'auto' || ['dhcp', 'pppoe'].includes(selected) ||
			_('Choose a physical port for this WAN protocol.');
	};

	o.write = (sid, value) => {
		const id = bridge['.name'];
		const auto = value === 'auto';
		const previous = uci.get('network', sid, 'device');
		const wan6 = uci.get('network', 'wan6', 'device');
		const manualDevice = 'xwrt_manual_wan';
		const mac = uci.get('network', sid, 'xwrt_wan_mac') || uci.get('network', sid, 'macaddr');
		if (uci.get('network', manualDevice, 'xwrt_managed') === '1')
			uci.remove('network', manualDevice);
		uci.set('network', sid, 'xwrt_autowan', auto ? '1' : '0');
		if (auto) {
			uci.unset('network', sid, 'device');
			uci.unset('network', id, 'ports');
			uci.set('network', id, 'xwrt_autowan', '1');
			if (uci.get('network', id, 'bridge_empty') !== '1') {
				uci.set('network', id, 'xwrt_bridge_empty', '1');
				uci.set('network', id, 'bridge_empty', '1');
			}
			if (wan6 && wan6 === previous) {
				uci.set('network', 'wan6', 'xwrt_autowan', '1');
				uci.set('network', 'wan6', 'device', '@wan');
			}
		} else {
			uci.set('network', sid, 'device', value);
			uci.set('network', id, 'ports', names.filter(port => port !== value));
			if (mac && !uci.get('network', manualDevice)) {
				uci.add('network', 'device', manualDevice);
				uci.set('network', manualDevice, 'name', value);
				uci.set('network', manualDevice, 'macaddr', mac);
				uci.set('network', manualDevice, 'xwrt_managed', '1');
			}
			uci.unset('network', id, 'xwrt_autowan');
			if (uci.get('network', id, 'xwrt_bridge_empty') === '1') {
				uci.unset('network', id, 'bridge_empty');
				uci.unset('network', id, 'xwrt_bridge_empty');
			}
			if ((wan6 && wan6 === previous) || uci.get('network', 'wan6', 'xwrt_autowan') === '1') {
				uci.set('network', 'wan6', 'device', value);
				uci.unset('network', 'wan6', 'xwrt_autowan');
			}
		}
	};

	const info = s.taboption('general', form.DummyValue, '_xwrt_wan_status', _('Detected WAN port'));
	info.modalonly = true;
	info.depends('_xwrt_wan_port', 'auto');
	info.load = () => L.resolveDefault(readStatus(), {}).then(result => {
		if (result.state === 'active' && ports[result.port])
			return label(result.port);
		if (result.state === 'ambiguous')
			return _('Multiple uplinks detected. Disconnect the extra uplinks or choose a port manually.');
		if (result.state === 'probing')
			return _('Checking connected ports…');
		return _('Waiting for an uplink');
	});

	return true;
}

return baseclass.extend({
	supported: () => L.resolveDefault(board(), {}).then(b => b.board_name === 'xiaomi,be10000'),
	add
});
