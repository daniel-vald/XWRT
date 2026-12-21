#!/bin/sh

. /lib/functions.sh

config_load factory_pwm
config_get mode led led_mode auto
config_get color led led_color 0420FF
config_get brightness led brightness 100
config_get fan_mode fan fan_mode auto
config_get min_rpm fan min_rpm 1500
config_get manual_rpm fan manual_rpm 2500

case "$color" in
	blue) color=0000FF ;;
	green) color=00FF00 ;;
	red) color=FF0000 ;;
	[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]) ;;
	*) color=0420FF ;;
esac
case "$brightness" in ''|*[!0-9]*) brightness=100 ;; esac
[ "$brightness" -le 100 ] 2>/dev/null || brightness=100
case "$mode" in off) brightness=0 ;; esac
case "$min_rpm" in ''|*[!0-9]*) min_rpm=1500 ;; esac
case "$manual_rpm" in ''|*[!0-9]*) manual_rpm=2500 ;; esac
[ "$min_rpm" -ge 1200 ] && [ "$min_rpm" -le 4500 ] || min_rpm=1500
[ "$manual_rpm" -ge "$min_rpm" ] && [ "$manual_rpm" -le 4500 ] || manual_rpm=2500
[ "$manual_rpm" -ge "$min_rpm" ] || manual_rpm=$min_rpm

rgb=$((0x$color))
for channel in red green blue; do
	case "$channel" in red) shift=16 ;; green) shift=8 ;; blue) shift=0 ;; esac
	led="/sys/class/leds/$channel:ambient/brightness"
	[ ! -w "$led" ] || printf '%s\n' "$(((rgb >> shift & 255) * brightness / 100))" > "$led"
done

for sensor in /sys/class/hwmon/hwmon*; do
	[ -r "$sensor/name" ] || continue
	read -r name < "$sensor/name"
	if [ "$name" = emc2305 ] && [ -w "$sensor/pwm1" ]; then
		fan=$sensor
		break
	fi
done
[ -n "$fan" ] || exit 1

# Give the fan a starting pulse. Leave cooling active if procd stops the service.
trap 'printf "%s\n" 255 > "$fan/pwm1"; exit 0' HUP INT TERM
printf '%s\n' 140 > "$fan/pwm1" || exit 1
sleep 4
while :; do
	temperature=0
	for zone in /sys/class/thermal/thermal_zone*; do
		[ -r "$zone/temp" ] || continue
		read -r value < "$zone/temp" || continue
		case "$value" in ''|*[!0-9]*) continue ;; esac
		[ "$value" -le "$temperature" ] || temperature=$value
	done
	read -r rpm < "$fan/fan1_input" || rpm=0
	read -r duty < "$fan/pwm1" || duty=255
	case "$rpm" in ''|*[!0-9]*) rpm=0 ;; esac
	case "$duty" in ''|*[!0-9]*) duty=255 ;; esac

	target=$min_rpm
	if [ "$temperature" -gt 50000 ]; then
		target=$((min_rpm + (temperature - 50000) / 10))
	fi
	[ "$fan_mode" != manual ] || [ "$manual_rpm" -le "$target" ] || target=$manual_rpm

	if [ "$temperature" -eq 0 ] || [ "$temperature" -ge 75000 ] || [ "$rpm" -eq 0 ]; then
		duty=255
	# The EMC2305 thermal interface rounds PWM to one of ten states.
	elif [ "$rpm" -lt "$((target - 100))" ]; then
		duty=$((duty + 26))
	elif [ "$rpm" -gt "$((target + 100))" ]; then
		duty=$((duty - 26))
	fi
	[ "$duty" -ge 77 ] || duty=77
	[ "$duty" -le 255 ] || duty=255
	printf '%s\n' "$duty" > "$fan/pwm1" || exit 1
	sleep 4
done
