# SPDX-License-Identifier: GPL-2.0-only

# Called by preinit after mounting the new NAND overlay and before the stock restore.
xwrt_extroot_log() {
	printf 'XWRT extroot: %s\n' "$*" >&2
	if [ -c /dev/kmsg ]; then printf '<5>XWRT extroot: %s\n' "$*" 2>/dev/null > /dev/kmsg || :; fi
}

xwrt_extroot_id() {
	[ -f "$1" ] && [ ! -L "$1" ] && [ "$(wc -c < "$1")" -eq 65 ] || return 1
	grep -Ex '[0-9a-f]{64}' "$1"
}

xwrt_extroot_dir() {
	[ -d "$1" ] && [ ! -L "$1" ]
}

xwrt_extroot_openclash_enable() {
	# Match OpenClash's uci_get_config(), including an overwrite section.
	uci "$@" -q get 'openclash.@overwrite[0].enable' ||
		uci "$@" -q get openclash.config.enable
}

xwrt_extroot_fstab() {
	local section target selected= enabled type options uuid
	for section in $(uci -c "$1" -P "$1/.uci" -q show fstab | sed -n 's/^\(fstab\..*\)=mount$/\1/p'); do
		target=$(uci -c "$1" -P "$1/.uci" -q get "$section.target") || continue
		case "$target" in /|/overlay) ;; *) continue ;; esac
		enabled=$(uci -c "$1" -P "$1/.uci" -q get "$section.enabled") || enabled=1
		case "$enabled" in 1|yes|on|true) ;; *) continue ;; esac
		[ "$target" = /overlay ] && [ -z "$selected" ] || return 1
		selected=$section
	done
	[ -n "$selected" ] || return 1
	type=$(uci -c "$1" -P "$1/.uci" -q get "$selected.fstype") || type=ext4
	[ "$type" = ext4 ] || return 1
	options=$(uci -c "$1" -P "$1/.uci" -q get "$selected.options") || options=
	case ",$options," in *,ro,*) return 1 ;; esac
	uuid=$(uci -c "$1" -P "$1/.uci" -q get "$selected.uuid") || return 1
	printf '%s\n' "$uuid" | grep -Ex '[[:xdigit:]]{8}(-[[:xdigit:]]{4}){3}-[[:xdigit:]]{12}'
}

xwrt_extroot_usb() {
	local dev=$1
	[ -b "$dev" ] || return 1
	case "$dev" in /dev/sd*) ;; *) return 1 ;; esac
	case "$(readlink -f "/sys/class/block/${dev##*/}")" in */usb[0-9]/*|*/usb[0-9][0-9]/*) ;; *) return 1 ;; esac
}

xwrt_extroot_uuid() {
	local dev=$1 uuid
	xwrt_extroot_usb "$dev" || return 1
	uuid=$(/sbin/block info "$dev" | awk -v device="$dev:" '
		$1 == device && index($0, " TYPE=\"ext4\"") {
			for (i = 2; i <= NF; i++) if ($i ~ /^UUID="/) {
				gsub(/^UUID="|"$/, "", $i); print tolower($i)
			}
		}')
	printf '%s\n' "$uuid" | grep -Ex '[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}'
}

# Normalize an extroot entry in a private copy of fstab before committing it.
xwrt_extroot_sync_fstab() (
	local dir=$1 state=$2 dev=$3 uuid=$4 section sections target old_uuid old_dev selected= options clean
	umask 022
	mkdir -p "$dir" "$state" || return 1
	[ -e "$dir/fstab" ] || : > "$dir/fstab"
	[ -f "$dir/fstab" ] && [ ! -L "$dir/fstab" ] || return 1
	sections=$(uci -c "$dir" -P "$state" -q show fstab) || return 1
	for section in $(printf '%s\n' "$sections" | sed -n 's/^\(fstab\..*\)=mount$/\1/p'); do
		target=$(uci -c "$dir" -P "$state" -q get "$section.target") || target=
		old_uuid=$(uci -c "$dir" -P "$state" -q get "$section.uuid") || old_uuid=
		old_dev=$(uci -c "$dir" -P "$state" -q get "$section.device") || old_dev=
		if [ "$target" = /overlay ] && [ -z "$selected" ]; then
			selected=$section
		elif [ "$target" = / ] || [ "$target" = /overlay ] ||
			[ "$(printf '%s' "$old_uuid" | tr 'A-F' 'a-f')" = "$uuid" ] || [ "$old_dev" = "$dev" ]; then
			uci -c "$dir" -P "$state" set "$section.enabled=0" || return 1
		fi
	done
	if [ -z "$selected" ]; then
		selected=$(uci -c "$dir" -P "$state" add fstab mount) || return 1
		selected="fstab.$selected"
	fi
	options=$(uci -c "$dir" -P "$state" -q get "$selected.options") || options=
	clean=$(printf '%s' "$options" | tr ',' '\n' | awk 'NF && $0 != "ro" { if (n++) printf ","; printf "%s", $0 }')
	if [ -n "$clean" ]; then
		uci -c "$dir" -P "$state" set "$selected.options=$clean" || return 1
	else
		uci -c "$dir" -P "$state" -q delete "$selected.options" || :
	fi
	uci -c "$dir" -P "$state" -q delete "$selected.device" || :
	uci -c "$dir" -P "$state" -q delete "$selected.label" || :
	uci -c "$dir" -P "$state" set "$selected.target=/overlay" &&
		uci -c "$dir" -P "$state" set "$selected.uuid=$uuid" &&
		uci -c "$dir" -P "$state" set "$selected.fstype=ext4" &&
		uci -c "$dir" -P "$state" set "$selected.enabled=1" &&
		uci -c "$dir" -P "$state" commit fstab || return 1
)

xwrt_extroot_device() {
	local dev
	dev=$(/sbin/block info | awk -v uuid="$1" '
		$1 ~ /^\/dev\/sd[a-z]+[1-9][0-9]*:$/ && index(tolower($0), " uuid=\"" tolower(uuid) "\"") && index($0, " TYPE=\"ext4\"") {
			n++; sub(/:$/, "", $1); device = $1
		}
		END { if (n == 1) print device; else exit (n == 0 ? 1 : 2) }
	') || return "$?"
	xwrt_extroot_usb "$dev" || return 1
	awk -v dev="$dev" '$1 == dev { mounted=1 } END { exit mounted }' /proc/mounts || return 1
	printf '%s\n' "$dev"
}

# Only recover a stale UUID when exactly one USB overlay matches the archived
# fstab and other saved configuration files. Inspect candidates read-only.
xwrt_extroot_recover_device() {
	local scratch=$1 archive=$2 id=$3 dev uuid selected= old path entry matches
	mkdir -p "$scratch/match" || return 1
	for path in etc/config/network etc/config/wireless etc/config/system; do
		entry=$(grep -Ex "(\\./)?$path" "$scratch/entries") || continue
		tar -xOzf "$archive" "$entry" > "$scratch/match/${path##*/}" || return 1
	done
	for dev in $(/sbin/block info | awk '$1 ~ /^\/dev\/sd[a-z]+[1-9][0-9]*:$/ && index($0, " TYPE=\"ext4\"") { sub(/:$/, "", $1); print $1 }'); do
		uuid=$(xwrt_extroot_uuid "$dev") || continue
		[ "$(xwrt_extroot_device "$uuid")" = "$dev" ] || continue
		mount -t ext4 -o ro,noload,nosuid,nodev,noexec "$dev" "$scratch/usb" || continue
		mounted=1
		old="$scratch/usb"
		if xwrt_extroot_dir "$old/.xwrt-upgrade-$id" &&
			xwrt_extroot_dir "$old/.xwrt-upgrade-$id/previous"; then old="$old/.xwrt-upgrade-$id/previous"; fi
		matches=0
		if xwrt_extroot_id "$old/.xwrt-build-id" >/dev/null &&
			xwrt_extroot_dir "$old/upper" && xwrt_extroot_dir "$old/work" &&
			xwrt_extroot_dir "$old/upper/etc" && xwrt_extroot_dir "$old/upper/etc/config" &&
			[ ! -L "$old/upper/etc/config/fstab" ] &&
			cmp -s "$scratch/original-fstab" "$old/upper/etc/config/fstab"; then
			for path in network wireless system; do
				[ -f "$scratch/match/$path" ] && [ ! -L "$old/upper/etc/config/$path" ] &&
					cmp -s "$scratch/match/$path" "$old/upper/etc/config/$path" && matches=$((matches + 1))
			done
		fi
		umount "$scratch/usb" || return 1
		mounted=
		[ "$matches" -ge 2 ] || continue
		[ -z "$selected" ] || return 2
		selected=$dev
	done
	[ -n "$selected" ] || return 1
	recovered_device=$selected
}

xwrt_extroot_merge_accounts() {
	local path base file
	for file in passwd group shadow; do
		path=$1/etc/$file
		base=$2/etc/$file
		if [ ! -e "$path" ] && [ ! -L "$path" ]; then continue; fi
		[ -f "$path" ] && [ ! -L "$path" ] && [ -s "$path" ] && [ -s "$base" ] || return 1
		awk -F: 'NR == FNR { seen[$1] = 1; next } !($1 in seen)' "$path" "$base" > "$3/accounts" || return 1
		cat "$3/accounts" >> "$path" || return 1
	done
}

xwrt_extroot_entries() {
	# Preserve user data while reserving package binaries and the boot path for the new ROM.
	awk '
		/^\// || /(^|\/)\.\.(\/|$)/ { bad=1; next }
		/\/$/ { next }
		{
			name=$0; sub(/^\.\//, "", name)
			if (name !~ /^(etc|root|opt|home|srv)\//) next
			if (name ~ /^etc\/(init\.d\/|rc\.d\/|apk\/|opkg\/|modules[^\/]*\/|openclash\/core\/)/) next
		if (name ~ /^etc\/(xwrt-build-id|xwrt-ota-revision|xwrt-ota-build|xwrt-ota-channel|\.extroot-uuid|\.extroot-default|profile)$/) next
			if (name == "etc/config/fstab") fstab++
			print
		}
		END { if (bad || fstab != 1) exit 1 }
	' "$1"
}

xwrt_extroot_recovery() {
	local archive=$1 entries=$2 scratch=$3 root=$4 id=$5 rom=$6
	local entry name src
	local marker=$root/.xwrt-extroot-recovery
	if [ "$(xwrt_extroot_id "$marker")" = "$id" ]; then return 0; fi
	awk '
		/^(\.\/)?etc\/(config\/(fstab|network|wireless|firewall|dhcp|dropbear|system)|passwd|group|shadow|hosts)$/ ||
		/^(\.\/)?etc\/dropbear\/(authorized_keys|dropbear_[[:alnum:]_]+_host_key)$/ ||
		/^(\.\/)?root\/\.ssh\/authorized_keys$/ { print }
	' "$entries" > "$scratch/recovery-files" || return 1
	mkdir -p "$scratch/recovery" || return 1
	tar -xzf "$archive" -T "$scratch/recovery-files" -C "$scratch/recovery" || return 1
	[ "$(du -sk "$scratch/recovery" | awk '{ print $1 }')" -le 4096 ] || return 1
	xwrt_extroot_merge_accounts "$scratch/recovery" "$rom" "$scratch" || return 1
	while IFS= read -r entry; do
		name=${entry#./}
		src=$scratch/recovery/$name
		[ -f "$src" ] && [ ! -L "$src" ] || return 1
		mkdir -p "$root/${name%/*}" || return 1
		cp -p "$src" "$root/$name" || return 1
	done < "$scratch/recovery-files"
	printf '%s\n' "$id" > "$marker.new" && sync && mv -f "$marker.new" "$marker" && sync
}

xwrt_extroot_keep_service_links() {
	local old=$1 upper=$2 service=$3 phase link target started=
	local links=$upper/etc/rc.d restore=$upper/etc/uci-defaults/10_disable_services
	xwrt_extroot_dir "$old/etc/rc.d" || return 0
	for phase in S K; do
		if [ "$phase" = K ] && [ -z "$started" ]; then return 0; fi
		for link in "$old/etc/rc.d"/"$phase"[0-9][0-9]"$service"; do
			[ -L "$link" ] || continue
			target=$(readlink "$link") || return 1
			case "$target" in "../init.d/$service"|"/etc/init.d/$service") ;; *) continue ;; esac
			xwrt_extroot_dir "$links" || mkdir -m 755 "$links" || return 1
			ln -s "../init.d/$service" "$links/${link##*/}" || return 1
			started=1
		done
	done
	# rcS takes its startup list before UCI defaults run. An old S link
	# starts the service even if rc.common enabled also expects a K link.
	if xwrt_extroot_dir "$upper/etc/uci-defaults" && [ -f "$restore" ] && [ ! -L "$restore" ]; then
		sed -i "s@^\(\[ ! -x '/etc/init\.d/$service' \] || '/etc/init\.d/$service'\) disable\$@\1 enable@" "$restore" || return 1
	fi
}

xwrt_extroot_keep_local() {
	local old=$1 upper=$2 rom=$3 path parent
	old=$(cd "$old" && pwd -P) || return 1
	# These XWRT services store data outside the default OpenWrt backup list.
	for path in etc/dvproxy etc/dvbackup etc/firewall.dv-security etc/nginx/xwrt-dvserver-http.conf \
		etc/openclash/DVproxy.yaml etc/openclash/proxy_provider/dvproxy.yaml \
		root/.ssh root/.local/share/adguardvpn-cli opt/adguardvpn_cli usr/bin/adguardvpn-cli \
		usr/bin/dvproxy usr/sbin/backup usr/libexec/dvbackup-xiaomi \
		etc/init.d/dv-runtime-compat etc/init.d/dv-security etc/init.d/dvproxy-agent \
		etc/init.d/dvproxy-notify etc/init.d/dvproxy-watchdog etc/init.d/xwrt-fail2ban-log; do
		[ -e "$old/$path" ] || [ -L "$old/$path" ] || continue
		parent=$old/${path%/*}
		[ "$(readlink -f "$parent")" = "$parent" ] || return 1
		case "$path" in
			usr/*|opt/adguardvpn_cli|etc/init.d/*)
				if [ -e "$rom/$path" ] || [ -L "$rom/$path" ]; then continue; fi
				;;
		esac
		# Do not copy OverlayFS opaque-directory or redirect attributes from the old upper.
		rsync -aA --no-devices --no-specials --ignore-existing --relative \
			"$old/./$path" "$upper/" || return 1
		case "$path" in
			etc/init.d/*) xwrt_extroot_keep_service_links "$old" "$upper" "${path##*/}" || return 1 ;;
		esac
	done
	return 0
}

xwrt_extroot_switch() {
	local disk=$1 stage=$2 id=$3
	local previous=$stage/previous next=$stage/next path old
	local stamp=$disk/.xwrt-build-id
	if [ "$(xwrt_extroot_id "$stamp")" = "$id" ]; then
		xwrt_extroot_dir "$disk/upper" && xwrt_extroot_dir "$disk/work"
		return "$?"
	fi
	old=$(xwrt_extroot_id "$stage/from") || return 1
	[ "$(xwrt_extroot_id "$next/.xwrt-build-id")" = "$id" ] || return 1
	if [ ! -e "$previous" ] && [ ! -L "$previous" ]; then mkdir -m 700 "$previous" || return 1; fi
	xwrt_extroot_dir "$previous" || return 1
	if [ -e "$stamp" ] || [ -L "$stamp" ]; then
		[ "$(xwrt_extroot_id "$stamp")" = "$old" ] &&
			[ ! -e "$previous/.xwrt-build-id" ] && [ ! -L "$previous/.xwrt-build-id" ] || return 1
		mv -f "$stamp" "$previous/.xwrt-build-id" && sync || return 1
	fi
	[ "$(xwrt_extroot_id "$previous/.xwrt-build-id")" = "$old" ] || return 1
	for path in upper work; do
		if [ ! -e "$previous/$path" ] && [ ! -L "$previous/$path" ]; then
			xwrt_extroot_dir "$next/$path" && xwrt_extroot_dir "$disk/$path" || return 1
			mv "$disk/$path" "$previous/$path" && sync || return 1
		fi
		xwrt_extroot_dir "$previous/$path" || return 1
		if [ -e "$next/$path" ] || [ -L "$next/$path" ]; then
			xwrt_extroot_dir "$next/$path" && [ ! -e "$disk/$path" ] && [ ! -L "$disk/$path" ] || return 1
			mv "$next/$path" "$disk/$path" || return 1
		fi
		xwrt_extroot_dir "$disk/$path" || return 1
	done
	sync && mv -f "$next/.xwrt-build-id" "$stamp" && sync
}

xwrt_extroot_stage() {
	local disk=$1 archive=$2 entries=$3 scratch=$4 id=$5 rom=$6
	local stage=$disk/.xwrt-upgrade-$id
	local old digest directory config enable next=$stage/next
	if [ "$(xwrt_extroot_id "$disk/.xwrt-build-id")" = "$id" ]; then
		xwrt_extroot_switch "$disk" "$stage" "$id"
		return "$?"
	fi
	digest=$(sha256sum "$archive") || return 1
	digest=${digest%% *}
	if [ ! -e "$stage" ] && [ ! -L "$stage" ]; then mkdir -m 700 "$stage" || return 1; fi
	xwrt_extroot_dir "$stage" || return 1
	if [ "$(xwrt_extroot_id "$stage/ready")" != "$digest" ]; then
		[ ! -e "$stage/ready" ] && [ ! -L "$stage/ready" ] && [ ! -e "$stage/previous" ] && [ ! -L "$stage/previous" ] || return 1
		old=$(xwrt_extroot_id "$disk/.xwrt-build-id") || return 1
		xwrt_extroot_dir "$disk/upper" && xwrt_extroot_dir "$disk/work" || return 1
		rm -rf -- "$next" && mkdir -m 700 "$next" && mkdir -m 755 "$next/upper" && mkdir -m 700 "$next/work" || return 1
		(umask 022; tar -xzf "$archive" -T "$entries" -C "$next/upper") || return 1
		xwrt_extroot_dir "$next/upper/etc" && xwrt_extroot_dir "$next/upper/etc/config" || return 1
		[ ! -L "$next/upper/etc/config/fstab" ] && cmp -s "$scratch/original-fstab" "$next/upper/etc/config/fstab" || return 1
		cp -p "$scratch/fstab" "$next/upper/etc/config/fstab" || return 1
		sha256sum < "$scratch/fstab" | cut -d ' ' -f1 > "$stage/fstab.sha256" || return 1
		config=$next/upper/etc/config
		if [ ! -e "$config/openclash" ] && [ ! -L "$config/openclash" ]; then config=$rom/etc/config; fi
		enable=required
		# Save the restored setting before OpenClash can disable itself on a boot failure.
		if [ -f "$config/openclash" ] && [ ! -L "$config/openclash" ] &&
			[ "$(xwrt_extroot_openclash_enable -c "$config" -C "$scratch/.uci" -t "$scratch/.uci")" = 0 ]; then
			enable=disabled
		fi
		printf '%s\n' "$enable" > "$stage/openclash-at-upgrade" || return 1
		xwrt_extroot_keep_local "$disk/upper" "$next/upper" "$rom" || return 1
		for directory in etc etc/config usr usr/bin usr/sbin usr/libexec opt; do
			if xwrt_extroot_dir "$next/upper/$directory"; then chmod 0755 "$next/upper/$directory" || return 1; fi
		done
		if xwrt_extroot_dir "$next/upper/root"; then chmod 0700 "$next/upper/root" || return 1; fi
		if xwrt_extroot_dir "$next/upper/root/.ssh"; then chmod 0700 "$next/upper/root/.ssh" || return 1; fi
		xwrt_extroot_merge_accounts "$next/upper" "$rom" "$scratch" || return 1
		printf '%s\n' "$old" > "$next/from" && mv -f "$next/from" "$stage/from" || return 1
		printf '%s\n' "$id" > "$next/.xwrt-build-id" || return 1
		printf '%s\n' "$digest" > "$next/ready" && sync && mv -f "$next/ready" "$stage/ready" && sync || return 1
	fi
	xwrt_extroot_switch "$disk" "$stage" "$id"
}

xwrt_extroot_boot_ready() {
	local previous=$1 service init path dev expected actual digest openclash_state=
	xwrt_extroot_wait_reason='system ubus is unavailable'
	ubus -t 3 call system board >/dev/null || return 1
	path=$previous/../openclash-at-upgrade
	if [ -f "$path" ] && [ ! -L "$path" ]; then openclash_state=$(cat "$path"); fi
	for service in network dropbear rpcd nginx dnsmasq adguardhome openclash dvproxy-agent dvproxy-watchdog; do
		init=/etc/init.d/$service
		[ -x "$init" ] && "$init" enabled || continue
		if [ "$service" = openclash ] && [ "$openclash_state" = disabled ] &&
			[ "$(xwrt_extroot_openclash_enable)" = 0 ]; then
			continue
		fi
		xwrt_extroot_wait_reason="$service is not running"
		"$init" running || return 1
	done
	xwrt_extroot_wait_reason='extroot mount or fstab UUID could not be verified'
	dev=$(awk '$2 == "/overlay" && $3 == "ext4" { print $1 }' /proc/mounts)
	expected=$(xwrt_extroot_fstab /etc/config) || return 1
	actual=$(xwrt_extroot_uuid "$dev") || return 1
	[ "$(printf '%s' "$expected" | tr 'A-F' 'a-f')" = "$actual" ] || return 1
	xwrt_extroot_wait_reason='restored fstab does not match the upgrade'
	if [ -f "$previous/../fstab.sha256" ]; then
		digest=$(xwrt_extroot_id "$previous/../fstab.sha256") || return 1
		printf '%s  /etc/config/fstab\n' "$digest" | sha256sum -c >/dev/null 2>&1 || return 1
	elif [ -f "$previous/upper/etc/config/fstab" ]; then
		cmp -s "$previous/upper/etc/config/fstab" /etc/config/fstab || return 1
	fi
	for path in root/.ssh/known_hosts etc/dvbackup/manual.identity.ed25519; do
		[ -f "$previous/upper/$path" ] || continue
		xwrt_extroot_wait_reason="restored $path does not match the previous overlay"
		cmp -s "$previous/upper/$path" "/$path" || return 1
	done
}

xwrt_extroot_cleanup() (
	local id old stage previous retired dev attempt=0 xwrt_extroot_wait_reason
	[ "$(cat /tmp/sysinfo/board_name 2>/dev/null)" = xiaomi,be10000 ] || return 0
	id=$(xwrt_extroot_id /rom/etc/xwrt-build-id) || return 0
	[ "$(xwrt_extroot_id /etc/xwrt-build-id)" = "$id" ] || return 0
	[ "$(xwrt_extroot_id /overlay/.xwrt-build-id)" = "$id" ] || return 0
	[ ! -e /.xwrt-extroot-upgrade.tgz ] && [ ! -e /sysupgrade.tgz ] || return 0
	dev=$(awk '$2 == "/overlay" && $3 == "ext4" && $4 ~ /^rw(,|$)/ { print $1 }' /proc/mounts)
	case "$dev" in /dev/sd*) ;; *) return 0 ;; esac
	case "$(readlink -f "/sys/class/block/${dev##*/}")" in */usb[0-9]/*|*/usb[0-9][0-9]/*) ;; *) return 0 ;; esac
	awk '$2 == "/" && $3 == "overlay" && $4 ~ /(^|,)upperdir=\/overlay\/upper(,|$)/ { ok=1 } END { exit !ok }' /proc/mounts || return 0
	stage=/overlay/.xwrt-upgrade-$id
	previous=$stage/previous
	retired=/overlay/.xwrt-cleanup-$id
	if [ ! -e "$retired" ] && [ ! -L "$retired" ]; then
		xwrt_extroot_dir "$stage" && xwrt_extroot_dir "$previous" || return 0
		old=$(xwrt_extroot_id "$stage/from") && xwrt_extroot_id "$stage/ready" >/dev/null || return 1
		[ "$old" != "$id" ] && [ "$(xwrt_extroot_id "$previous/.xwrt-build-id")" = "$old" ] || return 1
		xwrt_extroot_dir "$previous/upper" && xwrt_extroot_dir "$previous/work" || return 1
		until xwrt_extroot_boot_ready "$previous"; do
			if [ "$attempt" -ge 24 ]; then
				logger -t xwrt-extroot "USB extroot validation incomplete ($xwrt_extroot_wait_reason); retaining the previous overlay"
				return 1
			fi
			attempt=$((attempt + 1))
			sleep 5
		done
		awk -v path="$stage" '$5 == path || index($5, path "/") == 1 { exit 1 }' /proc/self/mountinfo || return 1
		mv "$stage" "$retired" && sync || return 1
	fi
	xwrt_extroot_dir "$retired" && [ ! -e "$stage" ] && [ ! -L "$stage" ] || return 1
	awk -v path="$retired" '$5 == path || index($5, path "/") == 1 { exit 1 }' /proc/self/mountinfo || return 1
	rm -rf -- "$retired" && sync || return 1
	logger -t xwrt-extroot "USB extroot verified; previous overlay removed ($id)"
)

xwrt_extroot_upgrade() (
	local original=/sysupgrade.tgz pending=/.xwrt-extroot-upgrade.tgz scratch archive entry uuid id dev
	local delay attempt=0 mounted= result recovered_device= recovered_uuid
	[ "$(cat /tmp/sysinfo/board_name 2>/dev/null)" = xiaomi,be10000 ] || return 1
	awk '$2 == "/overlay" && $3 == "ubifs" { found=1 } END { exit !found }' /proc/mounts || return 1
	id=$(xwrt_extroot_id /rom/etc/xwrt-build-id) || return 1
	archive=$original
	if [ ! -e "$original" ] && [ ! -L "$original" ]; then archive=$pending; fi
	[ -f "$archive" ] && [ ! -L "$archive" ] || return 1
	umask 077
	scratch=$(mktemp -d /tmp/xwrt-extroot.XXXXXX) || return 1
	trap 'if [ -z "$mounted" ] || umount "$scratch/usb"; then rm -rf -- "$scratch"; fi' EXIT
	mkdir "$scratch/.uci" "$scratch/usb" || return 1
	tar -tzf "$archive" > "$scratch/archive" || return 1
	xwrt_extroot_entries "$scratch/archive" > "$scratch/entries" || return 1
	entry=$(grep -Ex '(\./)?etc/config/fstab' "$scratch/entries") || return 1
	tar -xOzf "$archive" "$entry" > "$scratch/original-fstab" || return 1
	cp "$scratch/original-fstab" "$scratch/fstab" || return 1
	uuid=$(xwrt_extroot_fstab "$scratch") || return 1

	# Keep the archive available across boots with the USB drive disconnected.
	if [ "$archive" = "$original" ]; then
		if [ -e "$pending" ] || [ -L "$pending" ] || ! mv "$original" "$pending"; then
			xwrt_extroot_log 'Could not retain the upgrade archive on NAND'
			return 1
		fi
		sync
	fi
	if ! xwrt_extroot_recovery "$pending" "$scratch/entries" "$scratch" / "$id" /rom; then
		xwrt_extroot_log 'Recovery settings could not be restored; the upgrade archive was retained'
		return 0
	fi
	delay=$(uci -c "$scratch" -P "$scratch/.uci" -q get 'fstab.@global[0].delay_root') || delay=0
	case "$delay" in ''|*[!0-9]*|????*) delay=0 ;; esac
	[ "$delay" -ge 15 ] || delay=15
	[ "$delay" -le 120 ] || delay=120
	while :; do
		dev=$(xwrt_extroot_device "$uuid") && break
		result=$?
		if [ "$result" -eq 2 ]; then
			xwrt_extroot_log 'Duplicate USB UUID; using NAND recovery settings'
			return 0
		fi
		if [ "$attempt" -ge "$delay" ]; then
			if xwrt_extroot_recover_device "$scratch" "$pending" "$id"; then
				dev=$recovered_device
				recovered_uuid=$(xwrt_extroot_uuid "$dev") || return 0
				xwrt_extroot_sync_fstab "$scratch" "$scratch/.uci" "$dev" "$recovered_uuid" || return 0
				xwrt_extroot_log 'Recovered the USB partition by matching saved configuration'
				break
			fi
			xwrt_extroot_log 'Configured USB partition is unavailable; using NAND recovery settings'
			return 0
		fi
		attempt=$((attempt + 1))
		sleep 1
	done
	if mount -t ext4 -o rw,nosuid,nodev,noexec "$dev" "$scratch/usb"; then
		mounted=1
		if xwrt_extroot_stage "$scratch/usb" "$pending" "$scratch/entries" "$scratch" "$id" /rom &&
			umount "$scratch/usb"; then
			mounted=
			if ! cmp -s "$scratch/fstab" /etc/config/fstab; then
				cp -p "$scratch/fstab" /etc/config/fstab.new && sync &&
					mv -f /etc/config/fstab.new /etc/config/fstab && sync || return 0
			fi
			if ! rm -f "$pending" || ! sync; then
				xwrt_extroot_log 'USB settings restored; could not clear the NAND upgrade archive'
				return 0
			fi
			xwrt_extroot_log 'USB settings restored; restarting to activate the new overlay'
			reboot -f
			return 0
		fi
	fi
	xwrt_extroot_log 'USB migration incomplete; using NAND recovery settings and keeping the archive'
	return 0
)
