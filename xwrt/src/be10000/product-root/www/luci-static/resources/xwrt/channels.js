'use strict';
'require baseclass';

return baseclass.extend({
	filter(channels, band, mode) {
		const width = Number(mode.match(/\d+/)?.[0]) || 20;
		if (!channels || width === 20)
			return channels;

		const byNumber = new Map();
		for (let i = 0; i < channels.length; i += 3)
			byNumber.set(channels[i], channels[i + 2]);

		const result = [];
		let hasChannel = false;
		for (let i = 0; i < channels.length; i += 3) {
			const [number, label, info] = channels.slice(i, i + 3);
			let supported = info.available;
			if (number !== 'auto') {
				if (band === '2g') {
					const offset = number < 7 ? 4 : -4;
					supported &&= width === 40 && number !== 14 &&
						byNumber.get(number + offset)?.available &&
						!info.flags.includes(offset > 0 ? 'no_ht40+' : 'no_ht40-');
				} else {
					const first = number >= 149 ? 149 : number >= 100 ? 100 : 36;
					const count = width / 20;
					const start = first + Math.floor((number - first) / (count * 4)) * count * 4;
					const block = Array.from({ length: count }, (_, n) => start + n * 4);
					supported &&= block.includes(number) && block.every(channel => {
						const peer = byNumber.get(channel);
						return peer?.available && !peer.flags.includes(
							width === 40
								? (channel === start ? 'no_ht40+' : 'no_ht40-')
								: `no_${width}mhz`);
					});
				}
				hasChannel ||= supported;
			}
			result.push(number, label, { ...info, available: supported });
		}
		if (!hasChannel && result[0] === 'auto')
			result[2].available = false;
		return result;
	}
});
