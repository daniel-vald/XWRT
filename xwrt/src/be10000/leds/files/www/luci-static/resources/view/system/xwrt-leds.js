'use strict';
'require view';
'require form';
'require uci';

const layout = `
.xwrt-leds .cbi-section-node {
	margin: 0;
	padding: 0;
}
.xwrt-leds .cbi-section-node > .cbi-value {
	display: flex;
	align-items: center;
	gap: .6rem;
	margin: 0;
	padding: .25rem 0;
}
.xwrt-leds-columns {
	display: flex;
	justify-content: space-between;
	column-gap: 1rem;
}
.xwrt-leds-column {
	display: grid;
	grid-template-columns: minmax(0, max-content) max-content;
	align-content: start;
	align-items: center;
	column-gap: .6rem;
}
.xwrt-leds-column > .cbi-value:not(.hidden) { display: contents; }
.xwrt-leds .cbi-value label.cbi-value-title,
.xwrt-leds .cbi-value .cbi-value-field {
	flex: 0 1 auto;
	width: auto;
	margin: 0;
	padding: 0;
	text-align: left;
}
.xwrt-leds .xwrt-leds-column .cbi-value-field { padding-block: .25rem; }
.xwrt-leds .xwrt-leds-advanced { text-align: right; }
@media (max-width: 760px) {
	.xwrt-leds-columns {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
	}
	.xwrt-leds-column:nth-child(odd) { justify-self: start; }
	.xwrt-leds-column:nth-child(even) { justify-self: end; }
}
`;

const enabled = (led) => (led.trigger || 'none') !== 'none' || led.default === '1';

function switchGroup(leds, on) {
	for (const led of leds) {
		const name = led['.name'];
		if (on) {
			if (enabled(led))
				continue;
			const trigger = led.xwrt_saved_trigger || (led.dev ? 'netdev' : 'none');
			const brightness = led.xwrt_saved_default || (led.dev ? '0' : '1');
			uci.set('system', name, 'trigger', trigger);
			uci.set('system', name, 'default', brightness);
			uci.unset('system', name, 'xwrt_saved_trigger');
			uci.unset('system', name, 'xwrt_saved_default');
		} else if (enabled(led)) {
			uci.set('system', name, 'xwrt_saved_trigger', led.trigger || 'none');
			uci.set('system', name, 'xwrt_saved_default', led.default || '0');
			uci.set('system', name, 'trigger', 'none');
			uci.set('system', name, 'default', '0');
		}
	}
}

return view.extend({
	load() {
		return uci.load('system');
	},

	render() {
		const map = new form.Map('system', _('Indicators'));
		const section = map.section(form.TypedSection, 'system');
		section.anonymous = true;
		section.addremove = false;

		const all = section.option(form.Flag, 'xwrt_indicators_off', _('Turn all indicators off'));
		all.rmempty = false;

		const lan = [1, 2, 3, 4].map(port => [
			'eth' + port, _('Port') + ' ' + port,
			new RegExp(`^90000\\.mdio-1:0${port}:green:lan-${port}(?:[012])?$`)
		]);
		const columns = [
			[
				['status', _('System status'), /^white:status$/],
				['internet', _('Internet'), /^white:network$/]
			],
			lan.slice(0, 2),
			lan.slice(2),
			[
				['eth5', '5 · 10GE', /^90000\.mdio-1:00:green:lan-5$/],
				['sfp', '6 · 10G SFP+', /^green:sfp$/]
			]
		];
		const leds = uci.sections('system', 'led');
		for (const [id, label, pattern] of columns.flat()) {
			const members = leds.filter(led => pattern.test(led.sysfs || ''));
			if (!members.length)
				continue;
			const option = section.option(form.Flag, '_xwrt_' + id, label);
			option.rmempty = false;
			option.depends('xwrt_indicators_off', '0');
			option.retain = true;
			option.cfgvalue = () => members.some(enabled) ? '1' : '0';
			option.write = (sid, value) => switchGroup(members, value === '1');
		}
		const renderFields = section.renderUCISection.bind(section);
		section.renderUCISection = sid => renderFields(sid).then(fields => {
			const pairs = columns.map(column => E('div', { 'class': 'xwrt-leds-column' },
				column.map(([id]) => fields.querySelector(`[data-name="_xwrt_${id}"]`)).filter(Boolean)));
			fields.appendChild(E('div', { 'class': 'xwrt-leds-columns' }, pairs));
			return fields;
		});
		return map.render().then(node => E('div', { 'class': 'xwrt-leds' }, [
			E('style', {}, layout),
			node,
			E('p', { 'class': 'cbi-section xwrt-leds-advanced' }, E('a', {
				'class': 'btn cbi-button-neutral',
				'href': L.url('admin/system/leds')
			}, _('Advanced LED settings')))
		]));
	}
});
