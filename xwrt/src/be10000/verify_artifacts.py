#!/usr/bin/env python3
"""Check the BE10000 sysupgrade ROM and read-only RAM FIT before hardware testing."""

import argparse
import base64
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import zlib

from stage_offload import REGDB_SHA256

RELEASE = "26.12.16_BE10000"
RELEASE_20 = "26.12.20_XR10000"
RELEASE_22 = "26.12.22_XR10000"
RETAIL_ART_RELEASES = (RELEASE_20, RELEASE_22, "26.12.26_XR10000")
KERNEL_VERSION = "6.18.68"
BOARD = "sysupgrade-xiaomi_be10000"
XR_LUCI_FIXES = (
    "usr/lib/lua/luci/i18n/base.ru.lmo",
    "usr/share/ucode/luci/template/header.ut",
    "www/luci-static/resources/view/status/include/29_xwrt_ports.js",
    "www/luci-static/resources/view/status/include/30_network.js",
    "www/luci-static/resources/xwrt/acceleration.js",
    "www/luci-static/resources/xwrt/autowan.js",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def command(*args):
    return subprocess.check_output(args)


def property_value(fdt, node, key, kind="s"):
    return command("fdtget", "-t", kind, fdt, node, key).strip()


def unpack(image, directory):
    with tarfile.open(image) as archive:
        expected = [BOARD, f"{BOARD}/CONTROL", f"{BOARD}/kernel", f"{BOARD}/root"]
        require(sorted(archive.getnames()) == sorted(expected), "Unexpected sysupgrade TAR members")
        require(archive.extractfile(f"{BOARD}/CONTROL").read() == b"BOARD=xiaomi_be10000\n",
                "Unexpected sysupgrade board")
        for name in ("kernel", "root"):
            path = f"{BOARD}/{name}"
            require(archive.getmember(path).isfile(), f"Invalid sysupgrade member: {name}")
            with (directory / name).open("wb") as target:
                shutil.copyfileobj(archive.extractfile(path), target)
    metadata = json.loads(command("fwtool", "-i", "-", image))
    require(metadata.get("supported_devices") == ["xiaomi,be10000"], "Unexpected fwtool target")
    require(metadata["version"]["dist"] == "XWRT", "Invalid distribution in firmware metadata")
    return metadata["version"]["version"]


def extract_fit_payload(fit, images, config, kind, output):
    name = property_value(fit, config, kind)
    node = "/images/" + name.decode()
    command("dumpimage", "-T", "flat_dt", "-p", str(images.index(name)), "-o", output, fit)
    payload = output.read_bytes()
    digests = set()
    for subnode in command("fdtget", "-l", fit, node).decode().splitlines():
        hash_node = f"{node}/{subnode}"
        algorithm = property_value(fit, hash_node, "algo").decode()
        require(algorithm in ("crc32", "sha1", "sha256"), f"Unexpected FIT hash: {algorithm}")
        expected = (zlib.crc32(payload).to_bytes(4, "big") if algorithm == "crc32"
                    else hashlib.new(algorithm, payload).digest())
        recorded = property_value(fit, hash_node, "value", "bx").split()
        require(expected == bytes(int(byte, 16) for byte in recorded), f"FIT hash mismatch: {kind}")
        digests.add(algorithm)
    require(digests & {"sha1", "sha256"}, f"Missing cryptographic FIT hash: {kind}")
    return node, payload


def verify_fit(fit, directory, ram, offload=False, product=False, kernel_version=KERNEL_VERSION,
               models=(b"Xiaomi Router BE10000",), retail_art=False):
    default = property_value(fit, "/configurations", "default")
    require(default == b"config@al02-c4", "Unexpected U-Boot configuration")
    config = "/configurations/" + default.decode()
    images = command("fdtget", "-l", fit, "/images").splitlines()
    kernel_node, payload = extract_fit_payload(fit, images, config, "kernel", directory / "Image.compressed")
    dt = directory / "board.dtb"
    extract_fit_payload(fit, images, config, "fdt", dt)
    compression = property_value(fit, kernel_node, "compression")
    if ram:
        require(compression == b"lzma", "Unexpected RAM FIT compression")
        for key in ("load", "entry"):
            require(property_value(fit, kernel_node, key, "x") == b"70000000", f"Unexpected RAM address: {key}")
        image = lzma.decompress(payload, format=lzma.FORMAT_ALONE)
        require(len(image) <= 64 * 1024 * 1024, "RAM Image exceeds the BE10000 U-Boot limit")
    else:
        require(compression == b"gzip", "Unexpected NAND FIT compression")
        image = gzip.decompress(payload)
    require(image[56:60] == b"ARM\x64" and f"Linux version {kernel_version} ".encode() in image,
            "Unexpected kernel architecture or version")
    require(property_value(dt, "/", "compatible").split()[0] == b"xiaomi,be10000", "Unexpected DTB model")
    require(property_value(dt, "/", "model") in models, "Unexpected device display name")
    ethernet = "/soc@0/ethernet@3a000000/ethernet-ports"
    for port, label in ((1, b"wan"), (5, b"lan10g"), (6, b"sfp")):
        require(property_value(dt, f"{ethernet}/port@{port}", "label") == label, f"Unexpected port {port}")
    if retail_art:
        art = "/soc@0/spi@79b0000/flash@0/partitions/partition-0-art/nvmem-layout"
        for pcie, offset in (("10000000", "1010"), ("20000000", "33010"), ("18000000", "65010")):
            mac = f"{art}/macaddr@{offset}"
            wifi = f"/soc@0/pcie@{pcie}/pcie@0,0/wifi@0"
            require(property_value(dt, mac, "reg", "x") == f"{offset} 6".encode(), "Invalid factory radio MAC offset")
            require(property_value(dt, wifi, "nvmem-cells", "x") == property_value(dt, mac, "phandle", "x"),
                    "Radio MAC offset assigned to the wrong PCIe slot")
        require(property_value(dt, "/soc@0/mdio@90000/ethernet-phy@0/leds/led@2", "reg", "x") == b"2",
                "Missing AQR113C LED class configuration")
    if offload:
        dma = property_value(dt, "/soc@0/ethernet@3a000000/ethernet-dma", "interrupt-names").split()
        require(all(f"{ring}_{index}".encode() in dma
                    for ring in ("rxdesc", "rxfill", "txcmpl") for index in (1, 2, 3)),
                "The BE10000 DTB does not expose all Direct Switch ring interrupts")
    chosen = command("fdtget", "-p", dt, "/chosen").splitlines()
    require((b"xwrt,ram-test" in chosen) == ram, "Unexpected state of the RAM flash protection property")
    if product:
        park = "/reserved-memory/kexec-cpu-park@4d600000"
        require(property_value(dt, park, "reg", "x") == b"0 4d600000 0 1000",
                "Missing BE10000 kexec CPU parking region")
        require(property_value(dt, park, "compatible") == b"xwrt,be10000-kexec-handoff-v1",
                "Missing BE10000 CPU and RPM handoff protocol")
        require(b"no-map" in command("fdtget", "-p", dt, park).splitlines(),
                "The BE10000 kexec CPU parking region must be excluded from normal memory")
        require(b"xwrt,kexec-cpu-park" not in chosen, "Cold FIT must use the normal CPU boot path")
        require(b"BE10000 CPU parking ready" in image, "Missing BE10000 kexec kernel support")
        require(b"BE10000 RPM channel resumed after kexec" in image, "Missing BE10000 RPM channel handoff")
    require(property_value(dt, "/leds-rgb/bar-blue", "default-state") == b"on", "Missing early RGB default")
    require(all(marker in image for marker in (b"XWRT RAM test: MTD is read-only",
                                               b"XWRT RAM test: UBI attachment disabled")),
            "Missing built-in NAND protections")
    return image


def initramfs_archive(image):
    offset = 0
    while (offset := image.find(b"\xfd7zXZ\x00", offset)) != -1:
        try:
            decoder = lzma.LZMADecompressor()
            archive = decoder.decompress(image[offset:], max_length=256 * 1024**2)
        except lzma.LZMAError:
            offset += 6
            continue
        if decoder.eof and archive.startswith(b"070701"):
            return archive
        offset += 6
    raise ValueError("RAM Image does not contain a complete XZ-compressed initramfs")


def initramfs_files(image):
    archive = initramfs_archive(image)
    start = 0
    files = {}
    while archive[start:start + 6] == b"070701":
        end = start + 110
        size = int(archive[start + 54:start + 62], 16)
        name_size = int(archive[start + 94:start + 102], 16)
        require(name_size > 0 and archive[end + name_size - 1] == 0, "Invalid initramfs CPIO name")
        name = archive[end:end + name_size - 1].decode().removeprefix("./")
        if name == "TRAILER!!!":
            return files
        data = (end + name_size + 3) & ~3
        require(data + size <= len(archive), "Truncated initramfs entry")
        files[name] = memoryview(archive)[data:data + size]
        start = (data + size + 3) & ~3
    raise ValueError("Missing initramfs CPIO trailer")


def verify_ram_r6(paths, ram_file, squashfs_file):
    shared = (*XR_LUCI_FIXES, "www/luci-static/resources/view/network/interfaces.js",
              "www/luci-static/resources/protocol/6in4.js", "lib/netifd/proto/6in4.sh")
    for path in shared:
        require(ram_file(path) == squashfs_file(path), f"RAM and NAND differ in {path}")
    installed = ram_file("lib/apk/db/installed")
    for package in (b"6in4", b"kmod-sit", b"luci-app-autowan"):
        require(b"\nP:" + package + b"\n" in b"\n" + installed,
                f"Missing RAM package {package.decode()}")
    require(ram_file("etc/rc.d/S24xwrt-autowan") == b"../init.d/xwrt-autowan",
            "The Auto WAN service is disabled in RAM")
    for path in paths:
        if path.startswith(("etc/config/", "etc/uci-defaults/")):
            require(not re.search(rb"(?m)^[^#\n]*(?:\bproto\s+|\.proto=)['\"]?6in4\b", ram_file(path)),
                    f"A default 6in4 tunnel is configured by {path}")


def verify_offload(paths, get, directory, kernel_version=KERNEL_VERSION):
    actions = ("available", "detach", "refill_ready", "register", "start", "stop",
               "sync", "unregister", "vp_alloc", "vp_free", "vp_route")
    symbols = {f"qcom_ppe_ds_{action}" for action in actions}

    def module(name):
        hits = [path for path in paths
                if path.startswith(f"lib/modules/{kernel_version}/") and
                Path(path).name in (f"{name}.ko", f"{name}.ko.zst")]
        require(len(hits) == 1, f"Missing or ambiguous {kernel_version} module {name}")
        data = get(hits[0])
        if hits[0].endswith(".zst"):
            data = subprocess.run(["zstd", "-dc"], input=data, capture_output=True, check=True).stdout
        require(data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\x00",
                f"Expected an ARM64 module for {name}")
        output = directory / f"{name}.ko"
        output.write_bytes(data)
        version = command("modinfo", "-F", "vermagic", output)
        require(version.startswith(f"{kernel_version} ".encode()), f"Invalid vermagic for {name}")
        return output, version

    ppe, ppe_version = module("qcom-ppe")
    wifi, wifi_version = module("ath12k_wifi7")
    _, flow_version = module("nf_flow_table")
    _, nft_version = module("nft_flow_offload")
    require(ppe_version == wifi_version == flow_version == nft_version,
            "The offload modules use different kernel configurations")
    require(symbols <= set(re.findall(r"\b(qcom_ppe_ds_\w+)\b",
                                      command("nm", "-u", wifi).decode())),
            "The Wi-Fi driver does not import the full Direct Switch API")
    require(symbols <= set(re.findall(r"\b(qcom_ppe_ds_\w+)\b",
                                      command("nm", "--defined-only", ppe).decode())),
            "The PPE driver does not provide the full Direct Switch API")
    require(b"ppe_flowtable_setup_tc" in command("nm", "--defined-only", ppe),
            "The PPE driver does not include hardware flowtable offload")
    regdb = get("lib/firmware/ath12k/QCN9274/hw2.0/regdb.bin")
    require(hashlib.sha256(regdb).hexdigest() == REGDB_SHA256, "Invalid QCN9274 HW2 regulatory database")
    defaults = get("etc/uci-defaults/97-xwrt-ppe-offload")
    require(all(f"firewall.@defaults[0].{name}=1".encode() in defaults
                for name in ("flow_offloading", "flow_offloading_hw")),
            "Hardware flow offload defaults are missing")


def verify_hardware(get):
    files = {
        "etc/init.d/factory-pwm": b"/usr/libexec/xwrt-be10000-pwm",
        "etc/config/factory_pwm": b"option fan_mode 'auto'",
        "usr/libexec/xwrt-be10000-pwm": b"/sys/class/thermal/thermal_zone",
        "etc/board.d/01-xwrt-be10000-leds": b'"white:network" wan',
    }
    for path, marker in files.items():
        require(marker in get(path), f"Missing BE10000 hardware configuration in {path}")
    require(b'"System" "white:status"' in get("etc/board.d/01-xwrt-be10000-leds"),
            "Missing System LED default")


def verify_root(root, version=RELEASE):
    def get(path):
        return command("unsquashfs", "-cat", root, path)

    greeting = (b"${xiaomi_release%_XR10000}", b"Welcome to Xiaomi Router 10000",
                b"${xiaomi_busybox%.0}") if version.endswith("_XR10000") else (b"${xiaomi_release%_BE10000}",)
    required = {
        "etc/openwrt_release": (f"DISTRIB_RELEASE='{version}'".encode(), b"DISTRIB_MAINTAINER='DV'"),
        "usr/lib/os-release": b'XWRT_MAINTAINER="DV"',
        "usr/bin/zsh": b"\x7fELF",
        "opt/AdGuardHome/AdGuardHome": b"\x7fELF",
        "etc/openclash/core/clash_meta": b"\x7fELF",
        "etc/init.d/openclash": b'[ -O "$CLASH" ] && [ -G "$CLASH" ] || chown root:root "$CLASH"',
        "etc/init.d/xwrt-luci-rdns": b"/etc/xwrt-luci-rdns.conf",
        "etc/xwrt-luci-rdns.conf": (b"listen-address=127.0.0.1", b"port=1053", b"local=/in-addr.arpa/"),
        "usr/share/openclash/ui/metacubexd/index.html": b"<html",
        "usr/share/openclash/ui/zashboard/index.html": b"<html",
        "usr/bin/rsync": b"\x7fELF",
        "usr/lib/sftp-server": b"\x7fELF",
        "etc/config/ttyd": b"option enable '1'",
        "usr/libexec/dv-ttyd-session": b"/usr/libexec/xwrt-ttyd-login",
        "usr/libexec/xwrt-greeting.sh": (
            b"/bin/ash --help", b"Linux Kernel: %s BusyBox: %s Shell: %s", *greeting,
        ),
        "etc/nginx/conf.d/xwrt-ttyd.locations": b"/cgi-bin/luci/admin/system/ttyd/console/",
        "etc/profile": b"SSH_TTY",
        "etc/uci-defaults/98-xwrt-home": b"hostname=XWRT",
        "lib/wifi/mac80211.uc": (b'width = 80;' if version in RETAIL_ART_RELEASES else b'width = 160;',
                                  b'htmode = "EHT";', b'channel = 149;'),
        "www/luci-static/resources/view/network/wireless.js": (b'freq_ranges', b"allowsProtocol('vht')", b"allowsMode('EHT',160)"),
        "usr/share/luci/menu.d/luci-app-ddns.json": b'"title": "DDNS"',
        "usr/share/ucode/luci/template/themes/bootstrap/header.ut": b"/luci-static/xwrt/favicon.svg",
        "www/luci-static/resources/menu-bootstrap.js": (b"noopener noreferrer", b"admin/services/adguardhome"),
        "usr/lib/lua/luci/i18n/openclash.ru.lmo": b"\x00",
    }
    for path, value in required.items():
        markers = (value,) if isinstance(value, bytes) else value
        contents = get(path)
        require(all(marker in contents for marker in markers), f"Missing release content in {path}")
    listing = command("unsquashfs", "-lln", root).decode()
    require(not re.search(r"(?im)squashfs-root/etc/openclash/.*\.(dat|mmdb|mrs|ipset|db)$", listing),
            "Unexpected bundled OpenClash database")
    require("squashfs-root/usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh" in listing,
            "Missing zsh autosuggestions")
    require(not re.search(r"(?im)squashfs-root/etc/rc\.d/S\d+(ddns|pppoe-server|pppoe-relay|xl2tpd|vsftpd)\s", listing),
            "An unused service is enabled at boot")
    require(not re.search(rb"(?:vald\.fun|dvserver\.[a-z][a-z0-9-]+)", get("www/luci-static/resources/menu-bootstrap.js"), re.I),
            "Owner-specific AdGuard Home address in Bootstrap")
    require(b"admin/services/openclash" not in get("www/luci-static/resources/menu-bootstrap.js"),
            "Expected OpenClash to navigate in the same tab")
    require(b"xwrt-ttyd.locations" not in get("etc/nginx/conf.d/luci.locations"),
            "The ttyd location is already included by the nginx server configuration")
    return [line.split("squashfs-root/", 1)[1] for line in listing.splitlines()
            if "squashfs-root/lib/modules/" in line]


def verify_product(paths, get, version, public_wifi=False):
    description = f"{version} DV" if version.startswith("XWRT_") else f"XWRT {version} DV"
    release = get("etc/openwrt_release").splitlines()
    require(f"DISTRIB_RELEASE='{version}'".encode() in release, "Invalid release version in LuCI")
    require(f"DISTRIB_DESCRIPTION='{description}'".encode() in release, "Invalid release description in LuCI")
    os_release = get("usr/lib/os-release").splitlines()
    require(f'VERSION="{version}"'.encode() in os_release, "Invalid version in the system.board response")
    require(f'OPENWRT_RELEASE="{description}"'.encode() in os_release,
            "Invalid release description in the system.board response")
    require("usr/share/luci/menu.d/xwrt-mihomo.json" not in paths,
            "Duplicate OpenClash menu entry")
    require(not any(path.startswith("usr/share/luci/menu.d/") and "wireguard" in path for path in paths),
            "Unexpected WireGuard page")
    status = "www/luci-static/resources/view/status/include"
    require(all(f"{status}/{view}" not in paths for view in ("15_xwrt_acceleration.js", "70_ddns.js")),
            "Separate acceleration or DDNS summary in the overview")
    files = {
        "usr/sbin/xwrt-ramboot": b'fdtput -t x "$work/board.dtb" /memory reg',
        "usr/bin/dumpimage": b"\x7fELF",
        "usr/bin/fdtget": b"\x7fELF",
        "usr/bin/fdtput": b"\x7fELF",
        "usr/bin/ucert": b"\x7fELF",
        "etc/uci-defaults/99-xwrt-wifi": b"key=XWRT1234" if public_wifi else b"/dev/random",
        "sbin/block": b"XWRT image differs or the overlay is unprovisioned",
        "usr/sbin/xwrt-extroot-prepare": b"/rom/etc/xwrt-build-id",
        "etc/opkg/keys/c1f865399a0f8df1": b"untrusted comment:",
        "lib/upgrade/platform.sh": b"REQUIRE_IMAGE_SIGNATURE=1",
        "usr/libexec/validate_firmware_image": b'"${REQUIRE_IMAGE_SIGNATURE:-0}" = 1',
        "lib/upgrade/xwrt-backup.sh": b"xwrt_filter_upgrade_files",
        "sbin/sysupgrade": b"sysupgrade_init_conffiles xwrt_filter_upgrade_files",
        "usr/libexec/xz-lzmautils": b"\x7fELF",
        "etc/profile.d/xwrt-ash.sh": b'"$HOME/.ash_history"',
        "root/.zshrc": b"ZSH_AUTOSUGGEST_STRATEGY=(history)",
        "usr/libexec/xwrt-ttyd-login": b"XWRT_TTYD_LOGIN=1",
        "sbin/fw4": b"reload-offload",
        "usr/share/firewall4/flowtable-watch.uc": b"RTM_NEWLINK",
        "usr/share/rpcd/ucode/xwrt-acceleration.uc": b"[HW_OFFLOAD]",
        "usr/share/rpcd/acl.d/xwrt-acceleration.json": b"xwrt.acceleration",
        "usr/share/luci/menu.d/xwrt-acceleration.json": b"admin/network/acceleration",
        f"{status}/10_system.js": b"acceleration.overviewRows",
        f"{status}/29_xwrt_ports.js": b"max-width:none",
        f"{status}/80_upnp.js": b"trackVisibility",
        "usr/share/rpcd/ucode/luci.upnp": b"instance.running",
        "etc/dv-ttyd.tmux.conf": b"set -g mouse off",
        "etc/modules-boot.d/60-hwmon-emc2305": b"emc2305",
        "etc/modules-boot.d/60-leds-pwm": b"leds-pwm",
        "www/luci-static/resources/view/network/xwrt-acceleration.js": b"flow_offloading_hw",
        "usr/share/luci/menu.d/xwrt-hardware.json": b"admin/system/xwrt-hardware",
        "usr/share/rpcd/acl.d/xwrt-hardware.json": b"factory_pwm",
        "www/luci-static/resources/view/system/xwrt-hardware.js": b"manual_rpm",
    }
    for path, marker in files.items():
        require(marker in get(path), f"Missing production component in {path}")
    public_key = base64.b64decode(get("etc/opkg/keys/c1f865399a0f8df1").splitlines()[1], validate=True)
    require(len(public_key) == 42 and public_key[:2] == b"Ed" and
            public_key[2:10].hex() == "c1f865399a0f8df1", "Unexpected XWRT signing key")
    if version.endswith("_XR10000") and "www/luci-static/resources/xwrt/autowan.js" in paths:
        ui_files = {
            "www/luci-static/resources/xwrt/autowan.js": (b"return baseclass.extend({",),
            f"{status}/29_xwrt_ports.js": (
                b"bridge-members", b"renderNetworksTooltip(pmap)",
                b"border:0;border-radius:0", "Не подключен".encode(),
            ),
            "usr/share/ucode/luci/template/header.ut": (b"/etc/xwrt-build-id",),
        }
        for path, markers in ui_files.items():
            require(all(marker in get(path) for marker in markers), f"Invalid XR10000 LuCI view {path}")
        # LuCI minifies the source-built views. The repack retains their original
        # spacing. Verify the same expressions in either representation.
        require(re.search(rb"E\('strong',\s*carrier\s*&&\s*role", get(f"{status}/29_xwrt_ports.js")),
                "Missing XR10000 port role label")
        require(re.search(rb"getTypeI18n\(\),\s*ifc\.getName\(\)", get(f"{status}/30_network.js")),
                "Missing XR10000 network type label")
    if public_wifi:
        wifi = get("etc/uci-defaults/99-xwrt-wifi").splitlines()
        settings = [
            b"set wireless.radio0.htmode=EHT160",
            b"set wireless.radio2.htmode=EHT40",
            b"for restored in /sysupgrade.tgz /tmp/sysupgrade.tar /.xwrt-extroot-upgrade.tgz /overlay/.xwrt-build-id; do",
            b"set wireless.default_radio0.ssid='XWRT 5.2 GHz'",
            b"set wireless.default_radio2.ssid='XWRT 2.4 GHz'",
            b"set wireless.default_radio0.encryption=sae-mixed",
            b"set wireless.default_radio2.encryption=sae-mixed",
        ]
        if version in RETAIL_ART_RELEASES:
            settings.extend((b"set wireless.radio0.country=US", b"set wireless.radio2.country=US"))
        for expected in settings:
            require(expected in wifi, f"Missing public Wi-Fi setting: {expected.decode()}")
    require(f"{status}/29_ports.js" not in paths, "Duplicate port status view")
    overview = get("usr/share/ucode/luci/template/admin_status/index.ut")
    require(b"_('Status')" not in overview, "Unexpected Status heading on the Overview page")
    require(re.fullmatch(rb"[0-9a-f]{64}\n", get("etc/xwrt-build-id")), "Missing ROM build identity")
    root = next(line for line in get("etc/shadow").splitlines() if line.startswith(b"root:"))
    require(root.split(b":", 2)[1] == b"", "Expected root to have an empty initial password")
    upnp = get("etc/config/upnpd").splitlines()
    for option in (rb"enabled\s+0", rb"secure_mode\s+1", rb"enable_natpmp\s+1", rb"enable_upnp\s+1"):
        require(any(re.fullmatch(rb"\s*option\s+" + option + rb"\s*", line) for line in upnp),
                f"Unexpected UPnP default for {option}")
    require(all(f"etc/init.d/{service}" in paths for service in ("pppoe-server", "pppoe-relay", "xl2tpd", "vsftpd")),
            "Missing optional R26.12.13 network services")
    require(any(re.fullmatch(r"usr/lib/(?:lua/)?luci/i18n/upnp\.ru\.lmo", path) for path in paths),
            "Missing Russian translation for UPnP")
    if version in RETAIL_ART_RELEASES:
        for path, marker in {
            "usr/libexec/xwrt-autowan": b"last_wan_file=/etc/xwrt-autowan.last_wan",
            "lib/upgrade/keep.d/xwrt-autowan": b"/etc/xwrt-autowan.last_wan",
            "usr/share/ucode/fw4.uc": b"flowtable_devices_changed",
            "usr/share/firewall4/flowtable-watch.uc": b"RTM_DELLINK",
            "usr/share/luci/menu.d/luci-app-xwrt-leds.json": b"admin/system/xwrt-leds",
            "etc/init.d/xwrt-indicators": b"procd_add_reload_trigger system",
            "etc/uci-defaults/98-xwrt-indicators": b"90000.mdio-1:00:green:lan-5",
            "lib/netifd/proto/pppossh.sh": b"add_protocol pppossh",
            "www/luci-static/resources/protocol/pppossh.js": b"registerProtocol",
            "usr/lib/lua/luci/i18n/pppossh.ru.lmo": b"\x00",
        }.items():
            require(marker in get(path), f"Missing r10 feature in {path}")
        installed = get("lib/apk/db/installed")
        require(b"\nP:luci-app-xwrt-leds\nV:1.1.0-r5\n" in installed, "Missing updated LED package")
        system_menu = json.loads(get("usr/share/luci/menu.d/luci-mod-system.json"))
        require("title" not in system_menu["admin/system/leds"], "Duplicate LED menu entry")
        require(b"session.getLocalData('menu')" not in get("www/luci-static/resources/ui.js"),
                "Stale LuCI session menu cache")
        require(b"Customizes the behaviour of the device" not in get("www/luci-static/resources/view/system/leds.js"),
                "Unwanted LED configuration description")
        for package in (b"kmod-nft-socket", b"kmod-nf-socket", b"kmod-inet-diag", b"kmod-netlink-diag"):
            require(b"\nP:" + package + b"\n" in installed, f"Missing r10 kernel package {package.decode()}")
        handler = get("lib/netifd/proto/pppossh.sh")
        for marker in (b"/etc/ppp/pppossh_known_hosts", b"pppossh_prepare_ssh", b"StrictHostKeyChecking=yes"):
            require(marker in handler, f"Missing PPPoSSH integration: {marker.decode()}")
        require(b"\nP:pppossh\nV:7\n" in installed, "Missing PPPoSSH package release 7")
        require(b"/etc/ppp/pppossh_known_hosts\n" in get("lib/upgrade/keep.d/pppossh"),
                "Missing sysupgrade preservation for PPPoSSH pinned host keys")
    if version == RELEASE_22:
        board = get("lib/firmware/ath12k/QCN9274/hw2.0/board-2.bin")
        require(hashlib.sha256(board).hexdigest() ==
                "cb65ed04671c62a8cde0961cc7f7c262269fe2a103662904bd7e17ed408218a6",
                "Expected the three RC01 factory BDFs in board-2.bin")
        require(not any("xwrt-r18-" in path for path in paths), "Unexpected R18 diagnostics")
        for path, marker in {
            "www/luci-static/resources/view/network/wireless.js": b"xwrtChannels.filter",
            "www/luci-static/resources/xwrt/channels.js": b"no_ht40+",
            "usr/lib/lua/luci/i18n/xwrt-wifi.ru.lmo": b"\x00",
            "usr/libexec/xwrt-radio-txpower": b'iw dev "$ifname" set txpower limit',
            "etc/hotplug.d/net/10-xwrt-radio-txpower": b"/usr/libexec/xwrt-radio-txpower --device",
            "www/luci-static/resources/view/system/led-trigger/netdev.js": b"link-supported",
        }.items():
            require(marker in get(path), f"Missing R18 integration in {path}")
        mac80211 = get("lib/netifd/wireless/mac80211.sh")
        require(b"iw phy ${phy} set rts ${rts}${radio}" in mac80211 and
                b"` radio ${config.radio}`" in mac80211, "Missing per-radio RTS")
        require(b'"/usr/libexec/xwrt-radio-txpower", "--radio"' in mac80211 and
                b"iw phy ${phy} set txpower" not in mac80211, "Missing per-radio transmit power handling")
        installed = get("lib/apk/db/installed")
        for package in (b"kmod-ath", b"kmod-ath12k", b"kmod-cfg80211", b"kmod-mac80211", b"kmod-qcom-qmi-helpers"):
            require(b"\nP:" + package + b"\nV:6.18.68.7.2-r83\n" in installed,
                    f"Missing r83 radio package {package.decode()}")


def verify_feedback(get, revision):
    resources = "www/luci-static/resources"
    paths = {
        f"{resources}/xwrt/feedback.js": (b"xwrt-feedback.xwrt-relay.workers.dev", b"verifySender"),
        f"{resources}/view/status/include/10_system.js": (b"feedback.temperatureRow",),
        "usr/share/ucode/luci/template/themes/bootstrap/footer.ut": (b"xwrt-feedback-link",),
        "usr/share/ucode/xwrt_feedback.uc": (b"/sbin/logread", b"verification_failed", b"application/json"),
        "usr/share/luci/menu.d/xwrt-feedback.json": (b"admin/xwrt-feedback/send", b'"post": true'),
        "etc/xwrt-ota-revision": (f"{revision}\n".encode(),),
    }
    for path, markers in paths.items():
        contents = get(path)
        require(all(marker in contents for marker in markers), f"Missing XWRT feedback component in {path}")
        require(not re.search(rb"mailto:|\.eml\b|Authorization: Bearer|[0-9]{6,}:[A-Za-z0-9_-]{20,}", contents),
                f"Unexpected mail or relay credentials in {path}")


def verify_reduced_recovery(paths, get, revision):
    packages = set(re.findall(rb"^P:([^\n]+)", get("lib/apk/db/installed"), re.M))
    excluded = {b"adguardhome", b"luci-app-openclash", b"mihomo", b"fail2ban", b"libpython3-3.14"}
    require(not packages & excluded, "Unexpected service package in the recovery root")
    require(not any(re.search(rb"^(?:luci-app-)?(?:mi-?home|xiaomi-home|python3)(?:-|$)", package)
                    for package in packages), "Unexpected MiHome or Python package in the recovery root")
    require({b"dropbear", b"kmod-fs-ext4", b"kmod-usb-storage", b"kmod-usb-storage-uas", b"ucert"} <= packages,
            "Missing baseline recovery packages")
    require(not any(path.startswith(("etc/openclash/", "opt/AdGuardHome/", "usr/share/openclash/"))
                    for path in paths), "Unexpected OpenClash or AdGuard Home files in recovery")
    require(get("etc/xwrt-ota-revision") == f"{revision}\n".encode(), "Unexpected recovery revision")


def verify_r21(paths, get):
    resources = "www/luci-static/resources"
    build = int(get("etc/xwrt-ota-build"))
    feed = (b"/XWRT_26.12.26_XR10000-R21-build3/6.18.71-3-" if build >= 3 else
            b"/XWRT_26.12.26_XR10000-R21-build1/6.18.71-2-")
    expected = {
        f"{resources}/xwrt/feedback.js": (b" R21", b"release: targetRelease"),
        f"{resources}/view/network/xwrt-sfp.js": (b"1000base-x", b"2500base-x", b"10gbase-r"),
        "etc/config/xwrt-sfp": (b"option mode 'auto'",),
        "etc/init.d/xwrt-sfp": (b"xwrt,ram-test", b"procd"),
        "usr/libexec/xwrt-sfp": (b"xwrt_host_mode", b"watch_trial"),
        "usr/share/rpcd/ucode/xwrt-sfp.uc": (b"xwrt.sfp", b"configure"),
        "usr/share/rpcd/acl.d/xwrt-sfp.json": (b"xwrt.sfp", b"configure"),
        "usr/share/luci/menu.d/xwrt-sfp.json": (b"admin/network/sfp",),
        "lib/modules/6.18.71/sfp.ko": (b"DFP-34X-2C3", b"xwrt_host_mode"),
        "etc/apk/repositories.d/distfeeds.list": (feed,),
    }
    if build >= 3:
        expected["usr/libexec/xwrt-sfp"] += (b"timeout -s KILL",)
        expected["lib/modules/6.18.71/sfp.ko"] += (b"rtnl_lock_killable",)
    for path, markers in expected.items():
        contents = get(path)
        require(all(marker in contents for marker in markers), f"Missing R21 component in {path}")
    for path in ("etc/rc.d/S90xwrt-sfp", "usr/lib/lua/luci/i18n/xwrt-sfp.ru.lmo"):
        require(path in paths, f"Missing R21 boot hook or translation in {path}")


def verify_firewall_boot(paths):
    startup = {path for path in paths if re.fullmatch(r"etc/rc\.d/S\d+firewall(?:\.orig)?", path)}
    require(startup == {"etc/rc.d/S19firewall"}, f"Unexpected firewall startup entries: {sorted(startup)}")
    require("etc/init.d/firewall.orig" not in paths, "Firewall patch backup is installed as an init script")


def verify_r21_startup(paths, get, recovery=False):
    checks = {
        "usr/libexec/xwrt-autowan": (b'jsonfilter -q', b'current="$(wan_device)"'),
        "etc/xwrt-luci-rdns.conf": (b"listen-address=127.0.0.1", b"bind-dynamic"),
    }
    if not recovery:
        checks["etc/firewall.fail2ban"] = (b"/etc/init.d/fail2ban running",)
        checks["etc/init.d/adguardhome"] = (b'$work/data/filters', b'chmod 0700')
    for path, markers in checks.items():
        require(all(marker in get(path) for marker in markers), f"Missing R21 startup fix in {path}")
    require(any(path in paths for path in ("sbin/arp", "usr/sbin/arp")),
            "BusyBox arp is missing")


def verify_firmware_package_lock(get):
    packages = {}
    for record in get("lib/apk/db/installed").decode().strip().split("\n\n"):
        fields = dict(line.split(":", 1) for line in record.splitlines() if line[:2] in {"P:", "V:", "D:"})
        packages[fields["P"]] = fields
    lock = packages.pop(".xwrt-firmware", {})
    version = lock.get("V", "")
    require(version == "1" and f".xwrt-firmware={version}".encode() in get("etc/apk/world").splitlines(),
            "The firmware package lock is missing from APK world")
    require(set(lock["D"].split()) == {f"{name}={fields['V']}" for name, fields in packages.items()},
            "The APK lock does not match the ROM package set")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sysupgrade", type=Path)
    parser.add_argument("ram", type=Path)
    parser.add_argument("--autowan", action="store_true", help="Check the NAND Auto WAN release and model")
    parser.add_argument("--offload", action="store_true", help="Require hardware offload in both images")
    parser.add_argument("--hardware", action="store_true", help="Require the BE10000 fan and LED service")
    parser.add_argument("--product", action="store_true", help="Require the production LuCI views and RAM loader")
    parser.add_argument("--public-wifi", action="store_true", help="Check the public Wi-Fi defaults in the NAND ROM")
    release_checks = parser.add_mutually_exclusive_group()
    release_checks.add_argument("--r20", action="store_true", help="Check R20 feedback and recovery")
    release_checks.add_argument("--r21", action="store_true", help="Check R21 SFP+, feedback and recovery")
    parser.add_argument("--ram-r6", action="store_true", help="Check the r6 LuCI and 6in4 parity in the RAM FIT")
    parser.add_argument("--kernel-version", default=KERNEL_VERSION, help="Expected NAND kernel version")
    parser.add_argument("--ram-kernel-version", help="Expected recovery kernel version if different from NAND")
    parser.add_argument("--release-version", help="Expected NAND version when checking the production image")
    parser.add_argument("--ram-release-version", default=RELEASE, help="Expected version of the RAM recovery image")
    args = parser.parse_args()
    ram_kernel_version = args.ram_kernel_version or args.kernel_version
    if (args.public_wifi or args.ram_r6 or args.r20 or args.r21) and not args.product:
        parser.error("--public-wifi, --ram-r6, --r20 and --r21 require --product")
    with tempfile.TemporaryDirectory(prefix="xwrt-verify-") as temporary:
        work = Path(temporary)
        version = unpack(args.sysupgrade, work)
        if args.release_version is not None:
            require(version == args.release_version, "Invalid version in firmware metadata")
        verify_fit(work / "kernel", work, ram=False, offload=args.offload, product=args.product,
                   kernel_version=args.kernel_version, retail_art=version in RETAIL_ART_RELEASES,
                   models=(b"Xiaomi Router 10000",) if args.autowan else (b"Xiaomi Router BE10000",))
        recovery_models = (b"Xiaomi Router BE10000", b"Xiaomi Router 10000") if args.autowan else (
            b"Xiaomi Router BE10000",
        )
        ram = verify_fit(args.ram, work, ram=True, offload=args.offload, product=args.product,
                         kernel_version=ram_kernel_version, models=recovery_models,
                         retail_art=args.ram_release_version in RETAIL_ART_RELEASES)
        modules = verify_root(work / "root", version)
        if args.autowan:
            for path, marker in {
                "etc/uci-defaults/98-xwrt-autowan": b"network.wan.xwrt_autowan=1",
                "usr/libexec/xwrt-wan-probe": b"\x7fELF",
                "usr/libexec/xwrt-wan-led": b"white:network",
                "usr/libexec/xwrt-autowan": b"xwrt_wan_mac",
                "www/luci-static/resources/view/network/interfaces.js": b"xwrt.autowan",
                "lib/apk/db/installed": b"P:luci-app-autowan\n",
            }.items():
                require(marker in command("unsquashfs", "-cat", work / "root", path),
                        f"Missing Auto WAN integration in {path}")
        if args.offload or args.hardware or args.product:
            initramfs = initramfs_files(ram)

            def squashfs_file(path):
                return command("unsquashfs", "-cat", work / "root", path)

            def ram_file(path):
                return bytes(initramfs[path])

            if args.offload:
                verify_offload(modules, squashfs_file, work, args.kernel_version)
                verify_offload(initramfs, ram_file, work, ram_kernel_version)
            if args.hardware:
                verify_hardware(squashfs_file)
                verify_hardware(ram_file)
                require(ram_file("etc/rc.d/S12factory-pwm").rstrip(b"\0") == b"../init.d/factory-pwm",
                        "The BE10000 fan service is disabled in RAM")
                services = command("unsquashfs", "-ls", work / "root", "etc/rc.d").decode()
                require("squashfs-root/etc/rc.d/S12factory-pwm" in services,
                        "The BE10000 fan service is disabled in ROM")
                require(len(re.findall(r"/etc/rc\.d/S\d+factory-pwm(?:\s|$)", services)) == 1,
                        "Multiple BE10000 fan services scheduled at boot")
            if args.product:
                listing = command("unsquashfs", "-lln", work / "root").decode()
                paths = {line.split("squashfs-root/", 1)[1].split(" -> ", 1)[0]
                         for line in listing.splitlines() if "squashfs-root/" in line}
                verify_product(paths, squashfs_file, version, args.public_wifi)
                verify_product(initramfs, ram_file, args.ram_release_version)
                if args.r20 or args.r21:
                    revision = 21 if args.r21 else 20
                    verify_feedback(squashfs_file, revision)
                    verify_reduced_recovery(initramfs, ram_file, revision)
                if args.r21:
                    verify_r21(paths, squashfs_file)
                    build = int(squashfs_file("etc/xwrt-ota-build"))
                    if build >= 2:
                        verify_firmware_package_lock(squashfs_file)
                        verify_firmware_package_lock(ram_file)
                    if build >= 3:
                        verify_firewall_boot(paths)
                        verify_firewall_boot(initramfs)
                    if build >= 4:
                        verify_r21_startup(paths, squashfs_file)
                        verify_r21_startup(initramfs, ram_file, recovery=True)
                if args.ram_r6:
                    verify_ram_r6(initramfs, ram_file, squashfs_file)
                require(b"xwrt_extroot_upgrade && return" in squashfs_file("lib/preinit/80_mount_root"),
                        "Missing BE10000 extroot upgrade hook in NAND ROM")
                require(b"xwrt_extroot_switch()" in squashfs_file("lib/functions/xwrt-extroot-upgrade.sh"),
                        "Missing BE10000 extroot migration in NAND ROM")
    for path in (args.sysupgrade, args.ram):
        with path.open("rb") as stream:
            print(f"{hashlib.file_digest(stream, 'sha256').hexdigest()}  {path.name}")


if __name__ == "__main__":
    main()
