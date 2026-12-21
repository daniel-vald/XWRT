'use strict';
'require view';
'require form';
'require poll';
'require rpc';
'require ui';

const readStatus = rpc.declare({
	object: 'xwrt.nfc',
	method: 'status'
});

const configure = rpc.declare({
	object: 'xwrt.nfc',
	method: 'configure',
	params: [ 'enabled', 'network' ]
});

return view.extend({
	load() {
		return readStatus();
	},

	render(info) {
		const networks = info.networks || [];
		const map = this.map = new form.JSONMap({
			settings: {
				'.type': 'nfc',
				enabled: info.enabled ? '1' : '0',
				network: info.selected || networks[0]?.id || ''
			}
		}, _('Connect to Wi-Fi via NFC'),
			_('Enable NFC, choose a Wi-Fi network and save the settings. The router writes the selected network details to its built-in tag. To connect, hold an unlocked Android device with NFC and WSC support near the tag and confirm the connection on screen. Joining Wi-Fi this way is unavailable on iPhone due to iOS limitations.'));
		map.readonly = info.state === 'recovery' || !L.hasViewPermission();

		const section = map.section(form.NamedSection, 'settings', 'nfc', _('NFC settings'));
		const enabled = section.option(form.Flag, 'enabled', _('Enabled'));
		enabled.rmempty = false;

		const network = section.option(form.ListValue, 'network', _('Select a Wi-Fi network'));
		network.readonly = map.readonly || !networks.length;
		for (const item of networks)
			network.value(item.id, item.ssid);

		const labels = {
			select: _('Select an enabled WPA2 or WPA2/WPA3 Wi-Fi network.'),
			error: _('The NFC tag could not be updated.'),
			recovery: _('The NFC tag is read-only in RAM recovery.')
		};
		const state = E('p', { 'role': 'status' });
		const update = current => {
			state.textContent = labels[current.state] || '';
			state.hidden = !state.textContent;
		};
		update(info);
		poll.add(() => readStatus().then(update));
		return map.render().then(node => E('div', {}, [ state, node ]));
	},

	handleSave: null,
	handleSaveApply() {
		const map = this.map;
		if (map.readonly)
			return;
		return map.save().then(() => {
			const enabled = map.data.get('json', 'settings', 'enabled') === '1';
			const network = map.data.get('json', 'settings', 'network') || '';
			if (enabled && !network) {
				ui.addNotification(null, E('p', _('Select an enabled WPA2 or WPA2/WPA3 Wi-Fi network.')), 'danger');
				return;
			}
			return configure(enabled, network).then(result => {
				if (result.ok)
					window.location.reload();
				else
					ui.addNotification(null, E('p', _('The NFC tag could not be updated.')), 'danger');
			});
		});
	}
});
