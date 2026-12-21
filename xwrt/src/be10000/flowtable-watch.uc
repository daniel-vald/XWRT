// SPDX-License-Identifier: ISC
// Adapted from the BE10000 board integration authored by ViKing.
import * as rtnl from 'rtnl';
import * as uloop from 'uloop';

let pending;

function schedule() {
	if (pending)
		return;

	pending = uloop.timer(500, () => {
		pending = null;
		if (system([ '/sbin/fw4', '-q', 'reload-offload' ]) != 0)
			warn('Unable to reconcile flowtable devices\n');
	});
}

uloop.init();

// Ethernet and wireless members can appear, change bridges or disappear after
// netifd has brought up WAN and firewall4 has created the initial flowtable.
// fw4 checks the device set under its own lock before reloading the ruleset.
let listener = rtnl.listener(event => {
	if (event.msg?.ifname)
		schedule();
}, [ rtnl.const.RTM_NEWLINK, rtnl.const.RTM_DELLINK ], [ rtnl.const.RTNLGRP_LINK ]);

if (!listener)
	die(`Unable to watch network links: ${rtnl.error()}\n`);

listener.set_overrun_handler(schedule);
schedule();
uloop.run();
