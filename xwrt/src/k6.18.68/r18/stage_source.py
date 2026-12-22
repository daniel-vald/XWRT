#!/usr/bin/env python3
"""Stage R18 userspace changes in the freshly prepared OpenWrt source tree."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from repack import ADGUARDHOME_SHA256, ADGUARDHOME_VERSION, patch_ethernet, patch_mac80211, patch_wireless, replace
from repack import SRC
from ota.stage import stage as stage_ota
from stage_payloads import stage_adguardhome


HERE = Path(__file__).resolve().parent
RESOURCES = Path("www/luci-static/resources")


def stage(tree, inputs):
    luci = tree / "feeds/luci"
    network = luci / "modules/luci-mod-network/htdocs/luci-static/resources"
    system = luci / "modules/luci-mod-system"
    system_js = system / "htdocs/luci-static/resources"
    tools = luci / "modules/luci-base/src"
    subprocess.run(["make", "-C", tools, "jsmin", "po2lmo"], check=True)

    payloads = tree / "package/xwrt-home/payload"
    home = payloads / "xwrt-home"
    archive = inputs / "build3/AdGuardHome_linux_arm64.tar.gz"
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ADGUARDHOME_SHA256:
            raise ValueError("Unexpected AdGuard Home archive")
    stage_adguardhome(archive, payloads / "adguardhome")
    recipe = tree / "package/xwrt-home/Makefile"
    recipe.write_text(replace(recipe.read_text(), "VERSION:=1.0.2-r1", f"VERSION:={ADGUARDHOME_VERSION}"))
    shutil.copyfile(HERE / "public-wifi.sh", home / "etc/uci-defaults/99-xwrt-wifi")

    # The release's LuCI transformations use its minified JavaScript. Apply them
    # to the matching sources after running the pinned LuCI host minifier.
    with tempfile.TemporaryDirectory(prefix="xwrt-r18-ui-") as directory:
        root = Path(directory)
        sources = {
            RESOURCES / "view/network/wireless.js": network / "view/network/wireless.js",
            RESOURCES / "view/network/interfaces.js": network / "view/network/interfaces.js",
            RESOURCES / "tools/network.js": network / "tools/network.js",
            RESOURCES / "view/system/flash.js": system_js / "view/system/flash.js",
            RESOURCES / "view/system/leds.js": system_js / "view/system/leds.js",
        }
        for destination, source in sources.items():
            dest = root / destination
            dest.parent.mkdir(parents=True, exist_ok=True)
            with source.open("rb") as original, dest.open("wb") as target:
                subprocess.run([tools / "jsmin"], stdin=original, stdout=target, check=True)

        patch_wireless(root / RESOURCES / "view/network/wireless.js")
        patch_ethernet(root)
        leds = root / RESOURCES / "view/system/leds.js"
        description = ",_('Customizes the behaviour of the device <abbr title=\"Light Emitting Diode\">LED</abbr>s if possible.')"
        stylesheet = "E('link',{'rel':'stylesheet','href':L.resource('xwrt/led-modes.css')})"
        content = replace(leds.read_text(), description, "")
        leds.write_text(replace(content, "return m.render();}});",
                                f"return m.render().then(node=>E('div',[{stylesheet},node]));}}}});"))

        acl = Path("usr/share/rpcd/acl.d/luci-mod-system.json")
        (root / acl).parent.mkdir(parents=True)
        shutil.copyfile(system / "root" / acl, root / acl)
        data = json.loads((root / acl).read_text())
        data["luci-mod-system-config"]["read"]["ubus"]["network.device"] = ["status"]
        (root / acl).write_text(json.dumps(data, indent="\t") + "\n")
        for path in ("etc", "usr/libexec", RESOURCES / "xwrt"):
            (root / path).mkdir(parents=True, exist_ok=True)
        stage_ota(root, 18, 3)
        for destination, source in sources.items():
            shutil.copyfile(root / destination, source)
        shutil.copyfile(root / acl, system / "root" / acl)
        for path in ("etc/xwrt-ota-revision", "etc/xwrt-ota-build", "etc/xwrt-ota-channel",
                     "usr/libexec/xwrt-ota", "usr/libexec/xwrt-upload", RESOURCES / "xwrt/ota.js"):
            target = home / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / path, target)

    menu_path = system / "root/usr/share/luci/menu.d/luci-mod-system.json"
    menu = json.loads(menu_path.read_text())
    del menu["admin/system/leds"]["title"]
    menu_path.write_text(json.dumps(menu, indent="\t") + "\n")
    # Keep one owner for the LED trigger JavaScript in the APK database.
    netdev = home / RESOURCES / "view/system/led-trigger/netdev.js"
    shutil.copyfile(netdev, system_js / "view/system/led-trigger/netdev.js")
    netdev.unlink()
    patch_mac80211(tree / "package/network/config/wifi-scripts/files-ucode/lib/netifd/wireless/mac80211.sh")
    translation = home / "usr/lib/lua/luci/i18n/xwrt-wifi.ru.lmo"
    translation.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([tools / "po2lmo", HERE / "wifi.ru.po", translation], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openwrt", type=Path)
    parser.add_argument("inputs", type=Path)
    args = parser.parse_args()
    stage(args.openwrt.resolve(), args.inputs.resolve())
