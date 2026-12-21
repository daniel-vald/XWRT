#!/usr/bin/env python3
"""Add the retail BE10000 to the official OpenWrt qualcommbe target."""

import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
TARGET = Path("target/linux/qualcommbe")
OPENWRT = "2e42fc0fd297ffd7290d438edd038efcb2a629d6"
OPENWRT_DATE = "2026-12-12T23:16:43+00:00"
BOARD_SOURCE = "d58852d4b8dce5c519bf0fa8af59f6f6f14dd90e"
BDF_SHA256 = "5e57e56f3085b6dca60bfd6da6a145306ae0cc3c84e467c33150759a33491f45"
BOARD_FILES = (
    "ipq9570-be10000.dts",
    "ipq9574-common.dtsi",
    "ipq9574-common-qca8084.dtsi",
    "ipq9574-common-wifi-pci.dtsi",
)


def insert(original, anchor, change):
    if original.count(anchor) != 1:
        raise ValueError(f"Expected a single match for {anchor!r}")
    return original.replace(anchor, change, 1)


def board_dts(source):
    source = insert(source, 'model = "Xiaomi BE10000";', 'model = "Xiaomi Router 10000";')
    source += """
&{/reserved-memory} {
	kexec-cpu-park@4d600000 {
		compatible = "xwrt,be10000-kexec-handoff-v1";
		reg = <0x0 0x4d600000 0x0 0x1000>;
		no-map;
	};
};
"""
    source, lights = re.subn(r'(bar-blue \{[^}]*default-state = ")off(";)', r'\g<1>on\2', source)
    if lights != 1:
        raise ValueError("Unexpected BE10000 blue PWM LED")
    source = insert(source, '&ppe_port1 {\n\tlabel = "lan1";', '&ppe_port1 {\n\tlabel = "wan";')
    source = insert(source, '\t\t\tlabel = "wan";', '\t\t\tlabel = "lan10g";')
    source = insert(source, "label-mac-device = &ppe_port5;", "label-mac-device = &ppe_port1;")
    port1 = r"(&ppe_port1 \{\n\tlabel = \"wan\";\n\tnvmem-cells = <)&macaddr_art_6 0>"
    port5 = r"(ppe_port5: port@5 \{.*?nvmem-cells = <)&macaddr_art_0 0>"
    for pattern, cell in ((port1, "macaddr_art_0"), (port5, "macaddr_art_6")):
        source, matches = re.subn(pattern, rf"\g<1>&{cell} 0>", source, flags=re.S)
        if matches != 1:
            raise ValueError(f"Unexpected BE10000 MAC assignment for {cell}")
    return retail_radio_and_leds(source)


def retail_radio_and_leds(source):
    # MiWiFi RC01 obtains each radio's MAC from byte 16 of its ART calibration
    # record. Use those individual cells, including on units whose addresses
    # are not consecutive, with the ath12k firmware address as its fallback.
    layout = '\t\t\t\t\tcaldata_art_1000: calibration@1000 {'
    cells = ''
    for radio, offset in enumerate((0x1010, 0x33010, 0x65010), 1):
        cells += (f'\t\t\t\t\tmacaddr_wifi{radio}: macaddr@{offset:x} {{\n'
                  f'\t\t\t\t\t\treg = <0x{offset:x} 0x6>;\n\t\t\t\t\t}};\n\n')
        old = f'nvmem-cells = <&macaddr_art_6 {radio + 1}>;'
        source = insert(source, old, f'nvmem-cells = <&macaddr_wifi{radio}>;')
    source = insert(source, layout, cells + layout)

    # All LED access goes through the PHY drivers and LED class. The auxiliary
    # QCA8084 pins are grouped with their physical port in our LuCI page.
    for port in range(1, 5):
        anchor = f'&qca8084_phy{port} {{\n\tleds {{\n\t\t#address-cells = <1>;\n\t\t#size-cells = <0>;\n'
        primary = 2 if port == 1 else 0
        children = ''
        for index in range(3):
            if index == primary:
                continue
            children += (f'\n\t\tled@{index} {{\n\t\t\treg = <{index}>;\n'
                         '\t\t\tcolor = <LED_COLOR_ID_GREEN>;\n'
                         '\t\t\tfunction = LED_FUNCTION_LAN;\n'
                         f'\t\t\tfunction-enumerator = <{port * 10 + index}>;\n'
                         '\t\t\tactive-high;\n\t\t};\n')
        source = insert(source, anchor, anchor + children)
    source = insert(source, '\t\tnvmem-cell-names = "firmware";\n\t};',
                    '\t\tnvmem-cell-names = "firmware";\n\n'
                    '\t\tleds {\n\t\t\t#address-cells = <1>;\n\t\t\t#size-cells = <0>;\n'
                    '\t\t\tled@2 {\n\t\t\t\treg = <2>;\n'
                    '\t\t\t\tcolor = <LED_COLOR_ID_GREEN>;\n'
                    '\t\t\t\tfunction = LED_FUNCTION_LAN;\n'
                    '\t\t\t\tfunction-enumerator = <5>;\n'
                    '\t\t\t};\n\t\t};\n\t};')
    return source


def bdf_install():
    firmware = "$(1)/lib/firmware/ath12k/QCN9274"
    directories = [f"{firmware}/{version}" for version in ("hw1.0", "hw2.0")]
    commands = ["$(INSTALL_DIR) " + " ".join(directories)]
    commands.extend(f"$(INSTALL_DATA) ./files/board-xiaomi_be10000.qcn9274 {path}/board-2.bin"
                    for path in directories)
    return "\n".join(("define Package/ipq-wifi-xiaomi_be10000/install-overlay",
                      "\t" + " && ".join(commands), "endef"))


def wifi_defaults(source):
    source = insert(source, "let wlan = board_wlan();", '''let wlan = board_wlan();
let be10000 = trim(readfile('/tmp/sysinfo/board_name') ?? '') == 'xiaomi,be10000';''')
    source = insert(source, '''		if (htmode)
			htmode += width;''', '''		if (be10000 && band_name == "5G" && radio.index == 1) {
			// The upper 5 GHz radio covers 5715–5835 MHz.
			channel = 149;
		} else if (be10000 && band_name == "5G" && band.eht && band.max_width >= 160) {
			width = 80;
			htmode = "EHT";
		} else if (be10000 && band_name == "2G" && band.he) {
			htmode = "HE";
		}
		if (htmode)
			htmode += width;''')
    return insert(source, '''defaults?.ssid || "OpenWrt"''', '''defaults?.ssid || (be10000 ? "XWRT" : "OpenWrt")''')


def stage(openwrt, donor, source_bdf):
    if (openwrt / ".xwrt-openwrt-revision").read_text().strip() != OPENWRT:
        raise ValueError("Unexpected official OpenWrt revision")
    if (donor / ".xwrt-donor-revision").read_text().strip() != BOARD_SOURCE:
        raise ValueError("Unexpected BE10000 board source revision")
    version = (openwrt / "target/linux/generic/kernel-6.18").read_text()
    if "LINUX_VERSION-6.18 = .67\n" not in version:
        raise ValueError("OpenWrt must use the official Linux 6.18.67 source")

    target = openwrt / TARGET
    base = target / "ipq95xx/base-files"
    image = target / "image/ipq95xx.mk"
    bdf = openwrt / "package/firmware/ipq-wifi"
    recipe = bdf / "Makefile"
    board_name = "xiaomi_be10000"
    bdf_path = bdf / "files/board-xiaomi_be10000.qcn9274"
    board_data = source_bdf.read_bytes()
    if hashlib.sha256(board_data).hexdigest() != BDF_SHA256:
        raise ValueError("Unexpected QCN9274 board data")

    image_text = image.read_text()
    firmware = recipe.read_text()
    if board_name in image_text or board_name in firmware:
        raise ValueError("Expected the clean official target and BDF recipe")

    source_recipe = (donor / "package/firmware/ipq-wifi/Makefile").read_text()
    entry, = re.findall(r"(?m)^\$\(eval .*xiaomi_be10000,Xiaomi BE10000.*\)$", source_recipe)
    firmware = insert(firmware, "ALLWIFIBOARDS:= \\\n", "ALLWIFIBOARDS:= \\\n\txiaomi_be10000 \\\n")
    anchor = "$(foreach PACKAGE,$(ALLWIFIPACKAGES),$(eval $(call BuildPackage,$(PACKAGE))))"
    firmware = insert(firmware, anchor, "\n\n".join((entry, bdf_install(), anchor)))

    network = base / "etc/board.d/02_network"
    wifi = openwrt / "package/network/config/wifi-scripts/files/lib/wifi/mac80211.uc"
    new_wifi = wifi_defaults(wifi.read_text())
    case = 'case "$board" in\n\t8devices,kiwi-dvk)'
    network_text = insert(network.read_text(), case, '''case "$board" in
\txiaomi,be10000)
\t\tucidef_set_interfaces_lan_wan "lan2 lan3 lan4 lan10g sfp" "wan"
\t\t;;
\t8devices,kiwi-dvk)''')
    case = 'case "$board" in\n\taskey,sbe1v1k)'
    network_text = insert(network_text, case, '''case "$board" in
\txiaomi,be10000|\\
\taskey,sbe1v1k)''')

    upgrade = base / "lib/upgrade/platform.sh"
    upgrade_text = upgrade.read_text()
    upgrade_text = insert(upgrade_text, "REQUIRE_IMAGE_METADATA=1\n",
                          "REQUIRE_IMAGE_METADATA=1\nREQUIRE_IMAGE_SIGNATURE=1\n")
    validation = openwrt / "package/base-files/files/usr/libexec/validate_firmware_image"
    validation_text = insert(validation.read_text(),
        '[ "$FWTOOL_SIGNATURE" -ne 0 ] && notify_firmware_invalid\n', '''if [ "$FWTOOL_SIGNATURE" -ne 0 ]; then
	if [ "${REQUIRE_IMAGE_SIGNATURE:-0}" = 1 ]; then
		notify_firmware_broken
	else
		notify_firmware_invalid
	fi
fi
''')
    check_function = "platform_check_image() {\n\tcase \"$(board_name)\" in\n"
    image_check = (HERE / "be10000-upgrade.sh").read_text()
    upgrade_text = insert(upgrade_text, check_function, image_check + "\n" + check_function + '''\txiaomi,be10000)
\t\tbe10000_check_image "$1" || return 74
\t\treturn 0
\t\t;;
''')
    upgrade_function = "platform_do_upgrade() {\n\tcase \"$(board_name)\" in\n"
    upgrade_text = insert(upgrade_text, upgrade_function, upgrade_function + '''\txiaomi,be10000)
\t\tnand_do_upgrade "$1"
\t\t;;
''')
    caldata = base / "etc/hotplug.d/firmware/12-xwrt-be10000"
    profile = (HERE / "be10000.mk").read_text()
    board_files = {name: (donor / TARGET / "dts" / name).read_text() for name in BOARD_FILES}
    board_files[BOARD_FILES[0]] = board_dts(board_files[BOARD_FILES[0]])
    calibration = (HERE / "caldata.sh").read_text()
    board_patches = (
        "9995-xwrt-ubi-deduplicate-mtd-parameters.patch",
        "9996-xwrt-initramfs-xz-dictionary.patch",
        "9997-xwrt-be10000-kexec-rpm.patch",
        "9998-xwrt-be10000-kexec-cpu-park.patch",
        "9999-xwrt-protect-nand-in-ram.patch",
    )
    if any((target / "dts" / name).exists() for name in BOARD_FILES):
        raise ValueError("An official DTS would be overwritten")

    for name, content in board_files.items():
        (target / "dts" / name).write_text(content)
    image.write_text(image_text.rstrip() + "\n\n" + profile)
    recipe.write_text(firmware)
    bdf_path.parent.mkdir(exist_ok=True)
    bdf_path.write_bytes(board_data)
    network.write_text(network_text)
    wifi.write_text(new_wifi)
    upgrade.write_text(upgrade_text)
    validation.write_text(validation_text)
    for patch in board_patches:
        (target / "patches-6.18" / patch).write_bytes((HERE / patch).read_bytes())
    caldata.write_text(calibration)
    caldata.chmod(0o755)
    (openwrt / "version").write_text(f"{OPENWRT[:10]}\n")
    epoch = int(datetime.fromisoformat(OPENWRT_DATE).timestamp())
    (openwrt / "version.date").write_text(f"{epoch}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openwrt", type=Path)
    parser.add_argument("be10000_source", type=Path)
    parser.add_argument("board_data", type=Path)
    args = parser.parse_args()
    stage(args.openwrt, args.be10000_source, args.board_data)
