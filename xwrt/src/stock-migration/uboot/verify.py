#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Check the APPSBL ELF/MBN v6 wrapper, hashes and embedded XR10000 DTB."""

import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib


def require(condition, message):
    if not condition:
        raise ValueError(message)


def elf_load(path, wrapped=False):
    image = path.read_bytes()
    require(image[:7] == b"\x7fELF\x01\x01\x01", "Expected ELF32 little-endian")
    header = struct.unpack_from("<16sHHIIIIIHHHHHH", image)
    require(header[1:5] == (2, 40, 1, 0x4A400000), "Unexpected entry point or architecture")
    offset, entry_size, count = header[5], header[9], header[10]
    require(entry_size == 32, "Unexpected ELF program header format")
    segments = [struct.unpack_from("<8I", image, offset + i * entry_size) for i in range(count)]
    load = [s for s in segments if s[0] == 1]
    require(len(load) == 1, "Expected one loadable APPSBL segment")
    load = load[0]
    require(load[2:4] == (0x4A400000, 0x4A400000) and load[4] == load[5], "Invalid load address or size")
    payload = image[load[1]:load[1] + load[4]]
    require(len(payload) == load[4], "Truncated load segment")
    if wrapped:
        require(len(image) <= 1572864 and count == 4 and load[1] == 0x12000 and load[7] == 0x10000,
                "Unexpected APPSBL geometry")
        tags = segments[:2]
        require(tags[0][6] == 0x07000000 and tags[1][6] == 0x02200000 and
                tags[1][1] == 0x1000 and tags[1][4] == 240 and tags[1][7] == 4096,
                "Unexpected MBN hash segment")
        hash_offset = tags[1][1]
        mbn_header = struct.unpack_from("<12I", image, hash_offset)
        require(mbn_header == (21, 6, 0, 0, 192, 192, 0, 0, 0, 0, 0, 0), "Invalid MBN v6 header")
        hashes = image[hash_offset + 48:hash_offset + tags[1][4]]
        expected = (hashlib.sha384(image[:offset + count * entry_size]).digest() + bytes(48) +
                    hashlib.sha384(payload).digest() + bytes(48))
        require(hashes == expected, "Invalid MBN SHA-384 table")
        require(tags[1][2] >= load[2] + load[5] and tags[1][2] % 4096 == 0, "Overlapping hash segment")
    return payload


def embedded_dtb(payload):
    offset = 0
    candidates = []
    while True:
        offset = payload.find(b"\x1f\x8b\x08", offset)
        if offset < 0:
            break
        try:
            decoder = zlib.decompressobj(31)
            content = decoder.decompress(payload[offset:])
            if decoder.eof:
                current = 0
                while True:
                    current = content.find(b"\xd0\x0d\xfe\xed", current)
                    if current < 0:
                        break
                    size = struct.unpack_from(">I", content, current + 4)[0]
                    if 40 <= size <= len(content) - current:
                        require(current == 16 and struct.unpack_from("<II", content) == (1, 0x8050301),
                                "Unexpected compiled DTB table (use a clean build tree)")
                        candidates.append(content[current:current + size])
                    current += 4
        except (zlib.error, struct.error):
            pass
        offset += 3
    require(len(candidates) == 1, "Expected one compiled board DTB")
    return candidates[0]


def verify_dtb(dtb):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "xr10000.dtb"
        path.write_bytes(dtb)

        def get(node, property_name, kind="x"):
            return subprocess.check_output(["fdtget", "-t", kind, path, node, property_name], text=True).strip()

        require(get("/", "machid") == "8050301", "Wrong SMEM board ID")
        require(get("/", "config_name", "s") == "config@al02-c4", "Wrong Linux FIT configuration")
        require(get("/", "model", "s") == "XWRT Xiaomi Router 10000 (RC01)", "Wrong model")
        for name, value in {"switch_mac_mode0": "15", "switch_mac_mode1": "d", "switch_mac_mode2": "e",
                            "qca808x_gpio": "3c", "aquantia_gpio": "3d", "sfp_gpio": "40",
                            "aquantia_port": "4", "sfp_port": "5", "mdc_mdio_gpio": "26 27"}.items():
            require(get("/ess-switch", name) == value, f"Wrong Ethernet setting: {name}")
        for index, kind in enumerate(("6", "6", "6", "6", "3", "5")):
            node = f"/ess-switch/port_phyinfo/port@{index}"
            require(get(node, "phy_type") == kind, f"Wrong PHY type at port {index}")
            if index < 5:
                require(get(node, "phy_address") == str((1, 2, 3, 4, 0)[index]), "Wrong PHY address")
        require(get("/tlmm-gpio/key_gpio/reset", "gpio") == "2d", "Wrong reset GPIO")
        require(get("/tlmm-gpio/led_gpio/led_system_white", "gpio") == "28", "Wrong white LED GPIO")
        require(get("/tlmm-gpio/led_gpio/led_system_amber", "gpio") == "29", "Wrong amber LED GPIO")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("uboot", type=Path)
    parser.add_argument("factory", type=Path)
    parser.add_argument("--elf", type=Path, help="Unwrapped linked ELF, to compare its LOAD segment")
    args = parser.parse_args()
    payload = elf_load(args.uboot, wrapped=True)
    if args.elf:
        require(payload == elf_load(args.elf), "MBN code differs from compiled ELF")
    verify_dtb(embedded_dtb(payload))
    digest = hashlib.sha256(args.factory.read_bytes()).digest()
    require(digest in payload, "Pinned factory SHA-256 missing from U-Boot")
    for marker in (b"U-Boot 2016.01-XWRT-XR10000-DV", b"XWRT: factory SHA-256 mismatch",
                   b"XWRT: verified factory. Writing expanded rootfs.", b"flash rootfs 0x%lx 0x%lx",
                   b"flasherase 0:BOOTCONFIG", b"flasherase 0:BOOTCONFIG1", b"F50D2G41KA-83YIG2V"):
        require(marker in payload, f"Missing compiled component: {marker!r}")
    print(f"{hashlib.sha256(args.uboot.read_bytes()).hexdigest()}  {args.uboot.name}")


if __name__ == "__main__":
    main()
