'use strict';

import { access, readfile } from 'fs';
import { cursor } from 'uci';

const modeFile = '/sys/bus/platform/devices/sfp/xwrt_host_mode';
const state = '/var/run/xwrt-sfp/';
const profiles = [ 'auto', '1000base-x-on', '1000base-x-off', '2500base-x-off', '10gbase-r-off' ];

return {
	'xwrt.sfp': {
		status: {
			call: function() {
				const uci = cursor();
				const trial = split(trim(readfile(state + 'trial') ?? ''), ' ');
				const carrier = trim(readfile('/sys/class/net/sfp/carrier') ?? '');
				const speed = carrier == '1' ? int(readfile('/sys/class/net/sfp/speed')) : 0;
				return {
					active: trim(readfile(modeFile) ?? 'absent'),
					configured: uci.get('xwrt-sfp', 'port', 'mode') ?? 'auto',
					trial: trial[0],
					speed: speed,
					carrier: carrier == '1',
					reverted: trim(readfile(state + 'result') ?? '') == 'reverted',
					available: access(modeFile) && !access('/sys/firmware/devicetree/base/chosen/xwrt,ram-test')
				};
			}
		},
		configure: {
			args: { profile: '' },
			call: function(req) {
				const profile = req.args.profile;
				if (index(profiles, profile) < 0)
					return { ok: false };
				return { ok: system('/usr/libexec/xwrt-sfp request ' + profile) == 0 };
			}
		}
	}
};
