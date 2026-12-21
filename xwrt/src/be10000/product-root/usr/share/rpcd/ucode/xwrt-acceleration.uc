#!/usr/bin/env ucode

'use strict';

import { glob, open, readfile, stat } from 'fs';

function conntrack_counts() {
	let streams = open('/proc/net/nf_conntrack', 'r');
	if (!streams)
		return null;

	let counts = { hardware: 0, software: 0 };
	for (let line; (line = streams.read('line')) != null;) {
		if (index(line, '[HW_OFFLOAD]') >= 0)
			counts.hardware++;
		else if (index(line, '[OFFLOAD]') >= 0)
			counts.software++;
	}
	streams.close();
	return counts;
}

function status() {
	let flow = match(readfile('/sys/kernel/debug/ppe/active_flows') ?? '',
	                 /^\d+\s+\d+\s+(\d+)\/(\d+)/);
	let radios = [];
	for (let file in glob('/sys/kernel/debug/ath12k/pci-*/direct_switch') ?? []) {
		let state = match(readfile(file) ?? '', /^started:(\d+) stopped:(\d+) faulted:(\d+) peers:(\d+)/);
		if (state)
			push(radios, { running: state[1] == '1' && state[2] == '0',
			               faulted: state[3] == '1', peers: int(state[4]) });
	}
	return {
		ppe_loaded: !!stat('/sys/module/qcom_ppe'),
		ppe_flows: flow ? int(flow[1]) : null,
		ppe_capacity: flow ? int(flow[2]) : null,
		direct_switch: radios,
		conntrack: conntrack_counts()
	};
}

return { 'xwrt.acceleration': { status: { call: status } } };
