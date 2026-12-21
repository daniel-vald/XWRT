'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname,
	'files/www/luci-static/resources/view/system/xwrt-leds.js'), 'utf8');

const labels = [];
const form = {
	Map: class {
		section() {
			return {
				renderUCISection() {},
				option(type, name, label) {
					labels.push(label);
					return { depends() {} };
				}
			};
		}
		render() {
			return Promise.resolve({});
		}
	}
};

const leds = [
	'white:status', 'white:network',
	...Array.from({ length: 4 }, (unused, i) => {
		const port = i + 1;
		return `90000.mdio-1:0${port}:green:lan-${port}`;
	}),
	'90000.mdio-1:00:green:lan-5', 'green:sfp'
].map((sysfs, i) => ({ '.name': 'led' + i, sysfs, trigger: 'netdev' }));

const view = new Function('_', 'view', 'form', 'uci', 'E', 'L', source)(
	text => text,
	{ extend: options => options },
	form,
	{ sections: () => leds },
	(tag, attrs, children) => ({ tag, attrs, children }),
	{ url: value => value }
);

view.render().then(() => {
	assert.deepEqual(labels, [
		'Turn all indicators off', 'System status', 'Internet',
		'Port 1', 'Port 2', 'Port 3', 'Port 4', '5 · 10GE', '6 · 10G SFP+'
	]);
	console.log('Indicator page rendered all nine controls.');
}).catch(error => {
	console.error(error);
	process.exitCode = 1;
});
