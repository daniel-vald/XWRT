'use strict';
'require view';
'require rpc';
'require poll';
'require ui';

const status = rpc.declare({ object: 'xwrt.sfp', method: 'status' });
const configure = rpc.declare({ object: 'xwrt.sfp', method: 'configure', params: [ 'profile' ] });

const modes = {
	auto: _('Auto'),
	'1000base-x': '1000BASE-X',
	'2500base-x': '2500BASE-X',
	'10gbase-r': '10GBASE-R'
};

function modeOf(profile) {
	return profile?.replace(/-(on|off)$/, '') || 'auto';
}

return view.extend({
	load: status,
	handleSave: null,
	handleSaveApply: null,
	handleReset: null,

	render(info) {
		const canWrite = L.hasViewPermission();
		let current = info;
		let saving = false;
		const mode = E('select', { id: 'sfp-mode', class: 'cbi-input-select' },
			Object.entries(modes).map(([value, name]) => E('option', { value }, name)));
		mode.value = modeOf(info.trial || info.configured);
		const autoneg = E('input', { id: 'sfp-autoneg', type: 'checkbox' });
		autoneg.checked = !(info.trial || info.configured)?.endsWith('-off');
		const summary = E('p', { role: 'status', 'aria-live': 'polite' });
		const button = E('button', { type: 'button', class: 'btn cbi-button cbi-button-apply' }, _('Apply'));

		const refresh = () => {
			const locked = !canWrite || !current.available || !!current.trial || saving;
			mode.disabled = locked;
			autoneg.disabled = locked || mode.value !== '1000base-x';
			button.disabled = locked || (current.active === 'absent' && mode.value !== 'auto');
			const messages = [];
			if (!current.available)
				messages.push(_('SFP+ settings are unavailable.'));
			else if (current.active === 'absent')
				messages.push(_('SFP+ module is absent or initializing.'));
			else if (current.carrier)
				messages.push(_('Link up. Speed: %s Mbit/s.').format(current.speed > 0 ? current.speed : '–'));
			else
				messages.push(_('Link down.'));
			if (current.trial)
				messages.push(_('Testing %s. The previous mode will return if the link does not stabilize within 60 seconds.').format(modes[modeOf(current.trial)]));
			else if (current.reverted)
				messages.push(_('The port reverted after losing the link.'));
			summary.textContent = messages.join(' ');
		};

		const update = data => {
			if (!data.trial && (current.trial || data.configured !== current.configured)) {
				mode.value = modeOf(data.configured);
				autoneg.checked = !data.configured.endsWith('-off');
			}
			current = data;
			refresh();
		};

		mode.addEventListener('change', refresh);
		button.addEventListener('click', async () => {
			saving = true;
			refresh();
			const profile = mode.value === 'auto' ? 'auto' :
				mode.value + ((mode.value === '1000base-x' && autoneg.checked) ? '-on' : '-off');
			try {
				const result = await configure(profile);
				if (!result.ok)
					throw new Error();
				update(await status());
			} catch {
				ui.addNotification(null, E('p', _('The SFP+ port rejected the selected mode. Check the module and try again.')), 'danger');
			} finally {
				saving = false;
				refresh();
			}
		});
		refresh();
		poll.add(() => status().then(update), 3);

		return E('div', {}, [
			E('h2', {}, _('SFP+ port')),
			summary,
			E('div', { class: 'cbi-value' }, [
				E('label', { class: 'cbi-value-title', for: 'sfp-mode' }, _('Link mode')),
				E('div', { class: 'cbi-value-field' }, mode)
			]),
			E('div', { class: 'cbi-value' }, [
				E('label', { class: 'cbi-value-title', for: 'sfp-autoneg' }, _('Auto-negotiation')),
				E('div', { class: 'cbi-value-field' }, [
					autoneg,
					E('div', { class: 'cbi-value-description' },
						_('Auto-negotiation is configurable in 1000BASE-X. Auto follows the module and the driver.'))
				])
			]),
			button
		]);
	}
});
