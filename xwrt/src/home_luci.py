"""Apply the same home LuCI customizations to the image and the running router."""

import json
import re
from pathlib import Path


FILES = Path(__file__).with_name("home-luci")
TRANSLATIONS = json.loads((FILES / "translations.json").read_text())
MENU = {
    "luci-base.json": ("admin/nas", None),
    "luci-app-autoreboot.json": ("admin/system/autoreboot", "Перезагрузка по расписанию"),
    "luci-app-ddns.json": ("admin/services/ddns", "Динамический DNS"),
    "luci-app-ttyd.json": ("admin/system/ttyd", "Терминал"),
    "luci-mod-system.json": ("admin/system/reboot", "Перезагрузка"),
    "luci-app-upnp.json": ("admin/services/upnp", "UPnP"),
    "luci-app-ecm.json": ("admin/network/ecm", "Ускорение трафика ECM"),
    "rp08-ipv6.json": ("admin/network/rp08_ipv6", "Режим IPv6"),
    "luci-app-sfp-info.json": ("admin/status/sfp-info", "Состояние SFP+"),
}
MENU_DIR = "usr/share/luci/menu.d/"
WIRELESS = "www/luci-static/resources/view/network/wireless.js"
BOOTSTRAP = "www/luci-static/resources/menu-bootstrap.js"
BOOTSTRAP_HEADER = "usr/share/ucode/luci/template/themes/bootstrap/header.ut"
FACTORY_PWM_INIT = "etc/init.d/factory-pwm"
FACTORY_PWM_VIEW = "usr/lib/lua/luci/model/cbi/factory_pwm.lua"
CHINESE = re.compile(r"[\u3400-\u9fff]")
PATHS = (*TRANSLATIONS, *(MENU_DIR + name for name in MENU), BOOTSTRAP, BOOTSTRAP_HEADER, FACTORY_PWM_INIT)


def customize(path, content):
    """Keep package logic intact while changing the local menu and labels."""
    if path.startswith(MENU_DIR):
        name = path.removeprefix(MENU_DIR)
        items = json.loads(content)
        route, title = MENU[name]
        if title is None:
            items.pop(route, None)
        else:
            items[route]["title"] = title
        if name == "luci-base.json":
            items.pop("admin/vpn", None)
        if name == "luci-app-ttyd.json":
            items[route + "/ttyd"]["title"] = title
        if name == "luci-app-sfp-info.json":
            items[route]["depends"]["fs"] = {"/etc/luci-show-sfp-info": "file"}
        return (json.dumps(items, ensure_ascii=False, indent=2) + "\n").encode()

    source = content.decode()
    if path == BOOTSTRAP_HEADER:
        favicon = '<link rel="icon" href="/luci-static/xwrt/favicon.svg" type="image/svg+xml">'
        if favicon in source:
            return content
        old_icons = '\t\t<link rel="icon" href="{{ media }}/logo_48.png" sizes="48x48">\n' \
                    '\t\t<link rel="icon" href="{{ media }}/logo.svg" sizes="any">'
        if source.count(old_icons) != 1:
            raise ValueError("Unexpected Bootstrap favicon markup")
        return source.replace(old_icons, '\t\t' + favicon).encode()
    if path == FACTORY_PWM_INIT:
        command = '\tprocd_set_param command "$PROG" daemon'
        reload = '\tmigrate_config\n\t"$PROG" reload'
        if source.count(command) != 1 or source.count(reload) != 1:
            raise ValueError("Unexpected factory PWM service")
        return source.replace(command, '''\tlocal mode color effect brightness
\tmode="$(uci -q get factory_pwm.led.led_mode)"
\tcolor="$(uci -q get factory_pwm.led.led_color)"
\teffect="$(uci -q get factory_pwm.led.led_effect)"
\tbrightness="$(uci -q get factory_pwm.led.brightness)"
\tif [ "$mode:$color:$effect" = manual:0420FF:on ]; then
\t\tprocd_set_param command /usr/libexec/xwrt-factory-pwm "$color" "$brightness"
\telse
\t\tprocd_set_param command "$PROG" daemon
\tfi''').replace(reload, '\tstop\n\tstart').encode()
    if path == BOOTSTRAP:
        old = "const linkurl=submenu.firstElementChild?'#':L.url(url,child.name);"
        link = "'class':linkclass,'href':linkurl"
        attributes = ",'target':adguard?'_blank':null,'rel':adguard?'noopener noreferrer':null"
        if link + attributes in source:
            return content
        if source.count(old) != 1 or source.count(link) != 1:
            raise ValueError("Unexpected Bootstrap menu renderer")
        route = "const adguard=(url+'/'+child.name).replace(/^\\/+/, '')==='admin/services/adguardhome';"
        return source.replace(old, route + old).replace(link, link + attributes).encode()
    dictionary = TRANSLATIONS[path]
    originals = sorted(dictionary, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(original) for original in originals))
    source = pattern.sub(lambda match: dictionary[match[0]], source)
    if path == WIRELESS:
        source = source.replace(",'6g','6 GHz',{available:has_band_channels('6g')}", "")
        source = source.replace(",'EHT320','320 MHz',{available:htmodelist.EHT320}", "")
    if path == FACTORY_PWM_VIEW:
        anchor = 'color:value("blue", "Синий")'
        source = source.replace(anchor, anchor + '\n\tcolor:value("0420FF", "Синий (#0420FF)")')
    remaining = CHINESE.search(source)
    if remaining:
        raise ValueError(f"Untranslated text in {path}: {source[remaining.start():remaining.start() + 40]}")
    return source.encode()


def overlays():
    for path in sorted((FILES / "root").rglob("*")):
        if path.is_file():
            yield path.relative_to(FILES / "root").as_posix(), path.read_bytes()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    for path, content in [*((path, customize(path, (args.source / path).read_bytes())) for path in PATHS),
                          *overlays()]:
        destination = args.target / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
