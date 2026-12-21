'use strict';

import { cursor } from 'uci';

export function eligible(uci) {
	const profiles = {};
	uci.foreach('wireless', 'wifi-iface', (ap) => {
		if (ap.mode != 'ap' || ap.disabled == '1' || !ap.device ||
		    uci.get('wireless', ap.device) != 'wifi-device' ||
		    uci.get('wireless', ap.device, 'disabled') == '1' ||
		    !ap.ssid || length(ap.ssid) > 32 || !ap.key ||
		    length(ap.key) < 8 || length(ap.key) > 64 ||
		    !match(ap.encryption ?? '', /^(psk2|sae-mixed)([+](ccmp|aes|ccmp-256))?$/))
			return;
		profiles[ap['.name']] = ap;
	});
	return profiles;
}

export function selected(uci, profiles) {
	const id = uci.get('xwrt_nfc', 'settings', 'network');
	if (id)
		return profiles[id] ? id : null;
	const ssid = uci.get('xwrt_nfc', 'settings', 'ssid');
	for (let name in profiles)
		if (profiles[name].ssid == ssid)
			return name;
	return null;
}

function wsc_field(type, value) {
	return chr(type >> 8, type, length(value) >> 8, length(value)) + value;
}

export function wifi_record(ap) {
	const credential = wsc_field(0x1026, chr(1)) +
		wsc_field(0x1045, ap.ssid) +
		wsc_field(0x1003, chr(0, 0x20)) +
		wsc_field(0x100f, chr(0, 8)) +
		wsc_field(0x1027, ap.key) +
		wsc_field(0x1020, chr(255, 255, 255, 255, 255, 255));
	const type = 'application/vnd.wfa.wsc';
	const payload = wsc_field(0x100e, credential);
	return chr(0xd2, length(type), length(payload)) + type + payload;
}

export function status() {
	const uci = cursor();
	const profiles = eligible(uci);
	const networks = [];
	for (let id in profiles)
		push(networks, { id, ssid: profiles[id].ssid });
	return { networks, selected: selected(uci, profiles),
		enabled: uci.get('xwrt_nfc', 'settings', 'enabled') == '1' };
}
