'use strict';

import { access, readfile } from 'fs';
import { status } from 'xwrt-nfc';

return {
	'xwrt.nfc': {
		status: {
			call: function() {
				const info = status();
				info.state = access('/sys/firmware/devicetree/base/chosen/xwrt,ram-test') ?
					'recovery' : trim(readfile('/var/run/xwrt-nfc.status') ?? 'pending');
				return info;
			}
		},
		configure: {
			args: { enabled: false, network: '' },
			call: function(req) {
				const id = req.args.network ?? '';
				// UCI section names are the only user input passed to the command.
				if (!match(id, /^[a-zA-Z0-9_-]*$/))
					return { ok: false };
				const enabled = req.args.enabled ? '1' : '0';
				const rc = system("/usr/bin/flock -x /var/run/xwrt-nfc.lock /usr/bin/ucode /usr/libexec/xwrt-nfc-update configure " +
					enabled + " '" + id + "'");
				return { ok: rc == 0 };
			}
		}
	}
};
