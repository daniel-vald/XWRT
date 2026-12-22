'use strict';
'require baseclass';
'require form';
'require rpc';
'require uci';
'require tools.widgets as widgets';

const callDeviceStatus = rpc.declare({
	object: 'network.device',
	method: 'status',
	params: ['name'],
	expect: { '': {} }
});

const portSpeeds = {
	wan: [10, 100, 1000, 2500],
	lan2: [10, 100, 1000, 2500],
	lan3: [10, 100, 1000, 2500],
	lan4: [10, 100, 1000, 2500],
	lan10g: [100, 1000, 2500, 5000, 10000],
	sfp: []
};

const labels = {
	link: _('Link On'),
	link_10: _('Link 10M On'),
	link_100: _('Link 100M On'),
	link_1000: _('Link 1G On'),
	link_2500: _('Link 2.5G On'),
	link_5000: _('Link 5G On'),
	link_10000: _('Link 10G On'),
	half_duplex: _('Half Duplex'),
	full_duplex: _('Full Duplex'),
	tx: _('Transmit'),
	rx: _('Receive')
};

function choicesFor(name) {
	const choices = new Set(['link', 'tx', 'rx']);
	if (!Object.hasOwn(portSpeeds, name))
		return Promise.resolve([...choices]);

	return L.resolveDefault(callDeviceStatus(name), {}).then(status => {
		const modes = L.toArray(status['link-supported']);
		if (!modes.length) {
			for (const speed of portSpeeds[name])
				choices.add(`link_${speed}`);
			if (portSpeeds[name].length)
				choices.add('full_duplex');
		}
		for (const mode of modes) {
			const match = mode.match(/^(\d+)base\w+-(F|H)$/);
			if (!match)
				continue;
			const key = `link_${match[1]}`;
			if (Object.hasOwn(labels, key))
				choices.add(key);
			choices.add(match[2] === 'F' ? 'full_duplex' : 'half_duplex');
		}
		return Object.keys(labels).filter(key => choices.has(key));
	});
}

return baseclass.extend({
	trigger: _('Network device activity (kernel: netdev)'),
	description: _('The LED flashes with link status and activity on the configured interface.'),
	kernel: true,

	addFormOptions(s) {
		const dev = s.option(widgets.DeviceSelect, '_net_dev', _('Device'));
		dev.rmempty = true;
		dev.ucioption = 'dev';
		dev.modalonly = true;
		dev.noaliases = true;
		dev.depends('trigger', 'netdev');

		const mode = s.option(form.MultiValue, 'mode', _('Trigger Mode'));
		mode.rmempty = true;
		mode.modalonly = true;
		mode.depends('trigger', 'netdev');

		function setChoices(keys) {
			mode.keylist = [];
			mode.vallist = [];
			for (const key of keys)
				mode.value(key, labels[key]);
			mode.display_size = keys.length;
		}

		mode.load = function(section_id) {
			return choicesFor(uci.get('system', section_id, 'dev')).then(keys => {
				setChoices(keys);
				return form.MultiValue.prototype.load.call(this, section_id);
			});
		};
		mode.renderWidget = function(section_id, option_index, cfgvalue) {
			const choices = L.toArray(cfgvalue).filter(key => this.keylist.includes(key));
			return form.MultiValue.prototype.renderWidget.call(this, section_id, option_index, choices);
		};
		dev.onchange = function(ev, section_id, value) {
			return choicesFor(value).then(keys => {
				if (this.formvalue(section_id) !== value)
					return;
				setChoices(keys);
				const widget = mode.getUIElement(section_id);
				if (!widget)
					return;
				const selected = L.toArray(widget.getValue()).filter(key => keys.includes(key));
				widget.clearChoices(true);
				widget.addChoices(keys, labels);
				widget.options.display_items = keys.length;
				widget.setValue(selected);
			});
		};

		const interval = s.option(form.Value, 'interval', _('Interval'), _('milliseconds'));
		interval.rmempty = true;
		interval.modalonly = true;
		interval.placeholder = '50';
		interval.depends('trigger', 'netdev');
	}
});
