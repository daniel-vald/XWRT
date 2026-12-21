'use strict';

import { readfile } from 'fs';

return {
	'xwrt.autowan': {
		status: {
			call: function() {
				const fields = split(trim(readfile('/var/run/xwrt-autowan.status') ?? ''), ' ');
				return { state: fields[0] || 'waiting', port: fields[1] || '' };
			}
		}
	}
};
