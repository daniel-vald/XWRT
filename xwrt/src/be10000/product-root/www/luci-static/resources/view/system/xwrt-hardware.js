'use strict';
'require view';
'require form';

return view.extend({
	render() {
		const map = new form.Map('factory_pwm', _('Fan and RGB'));
		const fan = map.section(form.NamedSection, 'fan', 'factory_fan', _('Fan'));
		const fanMode = fan.option(form.ListValue, 'fan_mode', _('Mode'));
		fanMode.value('auto', _('Automatic'));
		fanMode.value('manual', _('Manual'));
		fanMode.rmempty = false;

		const minimum = fan.option(form.Value, 'min_rpm', _('Minimum fan speed (RPM)'));
		minimum.datatype = 'range(1200,4500)';
		minimum.rmempty = false;
		const manual = fan.option(form.Value, 'manual_rpm', _('Manual fan speed (RPM)'),
			_('Automatic thermal protection can increase the fan speed.'));
		manual.datatype = minimum.datatype;
		manual.depends('fan_mode', 'manual');
		manual.retain = true;
		manual.rmempty = false;

		const led = map.section(form.NamedSection, 'led', 'factory_led', _('RGB lighting'));
		const ledMode = led.option(form.ListValue, 'led_mode', _('Mode'));
		ledMode.value('auto', _('Enabled'));
		ledMode.value('off', _('Disabled'));
		ledMode.rmempty = false;
		const color = led.option(form.Value, 'led_color', _('RGB color (RRGGBB)'));
		color.depends('led_mode', 'auto');
		color.retain = true;
		color.rmempty = false;
		color.validate = (section, value) => /^(?:[\da-fA-F]{6}|blue|green|red)$/.test(value) ||
			_('Enter a six-digit hexadecimal color.');
		const brightness = led.option(form.Value, 'brightness', _('Brightness (%)'));
		brightness.datatype = 'range(0,100)';
		brightness.depends('led_mode', 'auto');
		brightness.retain = true;
		brightness.rmempty = false;
		return map.render();
	},
});
