#!/usr/bin/env python3
"""Stage the reproducible home applications and console changes for BE10000."""

import argparse
import base64
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import home_luci
from console.profile import FAILSAFE, configure_profile
from stage_payloads import copy, stage_openclash, stage_services

APP_SOURCE = HERE / "applications"
CONSOLE = HERE.parent / "console/root"
RELEASE_FIELDS = {
    "etc/openwrt_release": b"DISTRIB_MAINTAINER='DV'\n",
    "usr/lib/os-release": b'XWRT_MAINTAINER="DV"\n',
}
SSH_ZSH = b'''
if [ -z "${FAILSAFE:-}${ZSH_VERSION:-}" ] && [ -n "${SSH_TTY:-}" ] &&
   [ -t 0 ] && [ -t 1 ] && [ "$(id -u)" = 0 ] && [ -x /usr/bin/zsh ]; then
    exec /usr/bin/zsh -l
fi
'''
CONSOLE_BANNER = b'''if [ -z "${FAILSAFE:-}" ]; then
    . /usr/libexec/xwrt-greeting.sh
fi
'''


def stage_extroot_preinit(source):
    mount_hook = "\tboot_run_hook preinit_mount_root\n"
    upgrade_hook = mount_hook + '''
	if [ -r /rom/lib/functions/xwrt-extroot-upgrade.sh ]; then
		. /rom/lib/functions/xwrt-extroot-upgrade.sh
		xwrt_extroot_upgrade && return
	fi
'''
    if source.count(mount_hook) != 1:
        raise ValueError("Unexpected mount_root preinit hook")
    if upgrade_hook in source:
        return source
    return source.replace(mount_hook, upgrade_hook, 1)


def stage(openwrt, inputs_dir):
    release_hashes = HERE.parents[1] / "sources/xr10000-26.12.22/base/APPLICATIONS.SHA256"
    for index in (HERE / "inputs.sha256", release_hashes):
        for line in index.read_text().splitlines():
            expected, filename = line.split()
            with (inputs_dir / filename).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"{filename}: unexpected SHA-256")

    package = openwrt / "package/xwrt-home"
    if package.exists():
        raise FileExistsError(package)
    shutil.copytree(HERE / "autowan", openwrt / "package/luci-app-autowan")
    shutil.copytree(HERE / "nfc", openwrt / "package/luci-app-xwrt-nfc")
    shutil.copytree(HERE / "leds", openwrt / "package/luci-app-xwrt-leds")
    base_files = openwrt / "package/base-files/files"
    mount_root = base_files / "lib/preinit/80_mount_root"
    mount_root.write_text(stage_extroot_preinit(mount_root.read_text()))
    profile = base_files / "etc/profile"
    new_profile = configure_profile(profile.read_bytes())
    if SSH_ZSH not in new_profile:
        new_profile = new_profile.replace(FAILSAFE, FAILSAFE + SSH_ZSH, 1)
    new_profile = new_profile.replace(b'''if [ -n "${ZSH_VERSION:-}" ]; then
    . /usr/libexec/xwrt-greeting.sh
else
    [ -f /etc/banner ] && cat /etc/banner
fi
''', CONSOLE_BANNER, 1)
    release_files = {base_files / path: (base_files / path).read_bytes() for path in RELEASE_FIELDS}
    with tempfile.TemporaryDirectory(prefix="xwrt-home-", dir=package.parent) as temp:
        work = Path(temp)
        inputs = work / "inputs"
        inputs.mkdir()
        for source, target in (
            ("openclash.ipk", "openclash.ipk"),
            ("ttyd-dv2.ipk", "ttyd-dv2.ipk"),
            ("AdGuardHome_linux_arm64.tar.gz", "AdGuardHome_linux_arm64.tar.gz"),
            ("mihomo-linux-arm64-v1.19.35.gz", "mihomo.gz"),
        ):
            (inputs / target).symlink_to((inputs_dir / source).resolve())

        staging = work / "package"
        payload = staging / "payload"
        stage_openclash(inputs, payload)
        dashboards = payload / "luci-app-openclash/usr/share/openclash/ui"
        for name in ("metacubexd", "zashboard"):
            shutil.rmtree(dashboards / name)
        with tarfile.open(inputs_dir / "openclash-dashboards.tar.gz") as archive:
            archive.extractall(dashboards, filter="data")
        openclash_init = payload / "luci-app-openclash/etc/init.d/openclash"
        init = openclash_init.read_text()
        anchor = '   chown root:root "$CLASH"\n   procd_open_instance "openclash"'
        if init.count(anchor) != 1:
            raise ValueError("Unexpected OpenClash core startup")
        openclash_init.write_text(init.replace(anchor,
            '   [ -O "$CLASH" ] && [ -G "$CLASH" ] || chown root:root "$CLASH"\n'
            '   procd_open_instance "openclash"'))
        stage_services(inputs, payload)
        copy(APP_SOURCE / "adguardhome.init", payload / "adguardhome/etc/init.d/adguardhome", 0o755)
        copy(APP_SOURCE / "adguardhome.lua",
             payload / "adguardhome/usr/lib/lua/luci/controller/xwrt_adguardhome.lua")
        # OpenClash already supplies the menu entry used to manage its Mihomo core.
        copy(inputs_dir / "mihomo.LICENSE", payload / "mihomo/usr/share/licenses/mihomo/LICENSE")

        ttyd_session = payload / "ttyd/usr/libexec/dv-ttyd-session"
        session = ttyd_session.read_text()
        if session.count(" /bin/login\n") != 1:
            raise ValueError("Unexpected ttyd session launcher")
        ttyd_session.write_text(session.replace(" /bin/login\n", " /usr/libexec/xwrt-ttyd-login\n"))
        ttyd_config = payload / "ttyd/etc/config/ttyd"
        contents = ttyd_config.read_bytes()
        if contents.count(b"option enable '0'") != 1:
            raise ValueError("Unexpected ttyd startup configuration")
        ttyd_config.write_bytes(contents.replace(b"option enable '0'", b"option enable '1'"))
        (payload / "ttyd/lib/upgrade/keep.d/dv-ttyd-webui").write_text(
            "/etc/config/ttyd\n/etc/dv-ttyd.tmux.conf\n")

        home = payload / "xwrt-home"
        public_key = HERE.parents[1] / "signing/KEY_XWRT_XR10000.pub"
        comment, encoded = public_key.read_text().splitlines()
        data = base64.b64decode(encoded, validate=True)
        if comment != "untrusted comment: KEY_XWRT_XR10000" or len(data) != 42 or not data.startswith(b"Ed"):
            raise ValueError("Unexpected firmware signing key")
        copy(public_key, home / "etc/opkg/keys" / data[2:10].hex())
        console_modes = {".zshrc": 0o600, "xwrt-ttyd-login": 0o755}
        for path in CONSOLE.rglob("*"):
            if path.is_file() and path.name != "footer.ut":
                mode = console_modes.get(path.name, path.stat().st_mode & 0o777)
                copy(path, home / path.relative_to(CONSOLE), mode)
        tmux = payload / "ttyd/etc/dv-ttyd.tmux.conf"
        tmux.write_text(tmux.read_text().rstrip() + "\nset -g mouse off\n")
        for path in (HERE / "product-root").rglob("*"):
            if path.is_file():
                mode = 0o755 if path.parent.name in {"init.d", "uci-defaults", "sbin"} else 0o644
                copy(path, home / path.relative_to(HERE / "product-root"), mode)
        copy(home_luci.FILES / "root/www/luci-static/xwrt/favicon.svg", home / "www/luci-static/xwrt/favicon.svg")
        copy(HERE / "defaults.sh", home / "etc/uci-defaults/98-xwrt-home", 0o755)
        copy(HERE / "package.mk", staging / "Makefile")
        shutil.move(staging, package)
    profile.write_bytes(new_profile)
    procd_patches = openwrt / "package/system/procd/patches"
    procd_patches.mkdir(exist_ok=True)
    shutil.copyfile(HERE / "procd-ramboot.patch", procd_patches / "900-xwrt-ramboot.patch")
    firewall = openwrt / "package/network/config/firewall4"
    firewall_patches = firewall / "patches"
    firewall_patches.mkdir(exist_ok=True)
    watcher = HERE / "flowtable-watch.uc"
    source_patch = (HERE / "firewall4-reconcile-wifi.patch").read_text()
    watch_path = "root/usr/share/firewall4/flowtable-watch.uc"
    lines = watcher.read_text().splitlines()
    watcher_patch = f"--- /dev/null\n+++ b/{watch_path}\n@@ -0,0 +1,{len(lines)} @@\n"
    watcher_patch += "".join(f"+{line}\n" for line in lines)
    (firewall_patches / "900-xwrt-reconcile-wifi.patch").write_text(source_patch + watcher_patch)
    recipe = firewall / "Makefile"
    build = recipe.read_text()
    old_deps = "+ucode +ucode-mod-fs +ucode-mod-ubus +ucode-mod-uci\n"
    if build.count(old_deps) != 1:
        raise ValueError("Unexpected official firewall4 dependencies")
    build = build.replace("PKG_RELEASE:=1\n", "PKG_RELEASE:=3\n", 1)
    recipe.write_text(build.replace(old_deps, old_deps.rstrip() + " +ucode-mod-rtnl +ucode-mod-uloop\n"))
    fstools = openwrt / "package/system/fstools"
    patches = fstools / "patches"
    patches.mkdir(exist_ok=True)
    shutil.copyfile(HERE / "fstools-xwrt-extroot.patch", patches / "950-xwrt-extroot.patch")
    recipe = fstools / "Makefile"
    recipe.write_text(recipe.read_text().replace("PKG_RELEASE:=1\n", "PKG_RELEASE:=2\n", 1))
    rootfs = openwrt / "include/rootfs.mk"
    build = rootfs.read_text()
    service_denylist = 'echo " $(3) " | grep -q'
    if build.count(service_denylist) != 1:
        raise ValueError("Unexpected init service denylist in rootfs.mk")
    build = build.replace(service_denylist,
                          'echo " $(3) ddns pppoe-server pppoe-relay xl2tpd vsftpd " | grep -q')
    build_id = '''\t@( cd $(1) && set -o pipefail && \\
\t\tfind . -type f ! -path './etc/xwrt-build-id' -print0 | \\
\t\tLC_ALL=C sort -z | xargs -0r sha256sum | sha256sum | cut -d ' ' -f1 > etc/xwrt-build-id )
'''
    rootfs.write_text(build.replace("\t$(call mklibs,$(1))\n", "\t$(call mklibs,$(1))\n" + build_id))
    sysupgrade = base_files / "sbin/sysupgrade"
    update = sysupgrade.read_text()
    hooks = "include /lib/upgrade\n\ncreate_backup_archive() {"
    if update.count(hooks) != 1:
        raise ValueError("Unexpected sysupgrade backup function")
    update = update.replace(hooks, "include /lib/upgrade\n"
        'sysupgrade_init_conffiles="$sysupgrade_init_conffiles xwrt_filter_upgrade_files"\n\n'
        "create_backup_archive() {", 1)
    restore = '''				if ! $service enabled >/dev/null 2>&1; then
				disabled="$disabled$service disable\\n"
				fi'''
    if update.count(restore) != 1:
        raise ValueError("Unexpected sysupgrade service state backup")
    sysupgrade.write_text(update.replace(restore, '''				if "$service" enabled >/dev/null 2>&1; then
					disabled="$disabled[ ! -x '$service' ] || '$service' enable\\n"
				else
					disabled="$disabled[ ! -x '$service' ] || '$service' disable\\n"
				fi''', 1).replace('"$(echo -e $disabled)"', '"$(printf \'%b\' "$disabled")"', 1))
    for path, field in RELEASE_FIELDS.items():
        target = base_files / path
        content = release_files[target]
        if field not in content:
            content = content.rstrip(b"\n") + b"\n" + field
        target.write_bytes(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openwrt", type=Path)
    parser.add_argument("inputs", type=Path)
    args = parser.parse_args()
    stage(args.openwrt, args.inputs)
