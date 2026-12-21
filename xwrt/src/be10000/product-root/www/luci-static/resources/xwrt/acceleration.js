'use strict';
'require baseclass';
'require rpc';

const requestStatus = rpc.declare({ object: 'xwrt.acceleration', method: 'status' });

return baseclass.extend({
	load() {
		return L.resolveDefault(requestStatus(), null);
	},

	overviewRows(status) {
		if (!status)
			return [];

		return [
			[ _('PPE flow table entries'), status.ppe_flows != null ? '%d / %d'.format(status.ppe_flows, status.ppe_capacity) : null ],
			[ _('Hardware and software accelerated connections'), status.conntrack
				? '%d / %d'.format(status.conntrack.hardware, status.conntrack.software) : null ],
		];
	},

	rows(status) {
		if (!status)
			return [];

		const [ ppe ] = this.overviewRows(status);
		const radios = status.direct_switch || [];
		const active = radios.filter(radio => radio.running && !radio.faulted).length;
		const failed = radios.filter(radio => radio.faulted).length;
		return [
			[ _('NPU / PPE'), status.ppe_loaded ? _('Driver loaded') : _('Driver unavailable') ],
			ppe,
			[ _('Wi-Fi Direct Switch'), _('%d active / %d registered').format(active, radios.length) ],
			[ _('Direct Switch radio faults'), failed ],
			[ _('Hardware accelerated connections'), status.conntrack?.hardware ],
			[ _('Software accelerated connections'), status.conntrack?.software ],
		];
	},

	render(status) {
		if (!status)
			return E('p', _('Acceleration status unavailable'));
		return E('table', { class: 'table' }, this.rows(status).map(([ label, value ]) =>
			E('tr', { class: 'tr' }, [
				E('td', { class: 'td left', width: '33%' }, label),
				E('td', { class: 'td left' }, String(value ?? '—')),
			])
		));
	},
});
