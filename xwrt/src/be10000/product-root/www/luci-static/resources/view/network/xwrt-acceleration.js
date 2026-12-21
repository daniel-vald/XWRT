'use strict';
'require view';
'require form';
'require poll';
'require xwrt.acceleration as acceleration';

return view.extend({
	load() {
		return acceleration.load();
	},

	render(status) {
		const summary = E('div', {}, acceleration.render(status));
		poll.add(() => acceleration.load().then(data => summary.replaceChildren(acceleration.render(data))));

		const map = new form.Map('firewall', _('Traffic acceleration'));
		const defaults = map.section(form.TypedSection, 'defaults');
		defaults.anonymous = true;
		defaults.addremove = false;
		defaults.option(form.Flag, 'flow_offloading', _('Software flow offloading'));
		const hardware = defaults.option(form.Flag, 'flow_offloading_hw', _('Hardware flow offloading'));
		hardware.depends('flow_offloading', '1');
		return map.render().then(node => E('div', {}, [ summary, node ]));
	},
});
