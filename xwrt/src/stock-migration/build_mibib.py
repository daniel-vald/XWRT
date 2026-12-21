#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Generate both v4 Qualcomm MIBIB copies for the XR10000 NAND geometry."""

import argparse
import hashlib
from pathlib import Path
import struct


PAGE = 2048
BLOCK = 131072
# Name, size in physical eraseblocks, split user-table space into equal image and padding.
# Offsets are calculated in order. Only the two stock rootfs slots are merged.
PARTITIONS = (
    ("0:SBL1", 12, True),
    ("0:SBL1_1", 12, True),
    ("0:MIBIB", 8, True),
    ("0:BOOTCONFIG", 4, True),
    ("0:BOOTCONFIG1", 4, True),
    ("0:QSEE", 28, True),
    ("0:QSEE_1", 28, True),
    ("0:DEVCFG", 4, True),
    ("0:DEVCFG_1", 4, True),
    ("0:APDP", 4, True),
    ("0:APDP_1", 4, True),
    ("0:TME", 4, True),
    ("0:TME_1", 4, True),
    ("0:RPM", 4, True),
    ("0:RPM_1", 4, True),
    ("0:CDT", 4, True),
    ("0:CDT_1", 4, True),
    ("0:APPSBLENV", 4, True),
    ("0:APPSBL", 12, True),
    ("0:APPSBL_1", 12, True),
    ("0:ART", 10, False),
    ("0:ETHPHYFW", 8, True),
    ("0:TRAINING", 4, True),
    ("0:LICENSE", 2, False),
    ("rootfs", 960, False),
    ("bdata", 2, False),
    ("crash", 2, False),
    ("crash_syslog", 2, False),
    ("overlay", 560, False),
)


def crc32(data):
    """Qualcomm MSB-first CRC-32, polynomial 0x04c11db7, initial value zero."""
    crc = 0
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C11DB7 if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


def padded(data, length):
    if len(data) > length:
        raise ValueError("MIBIB record exceeds its page")
    return data.ljust(length, b"\xff")


def tables():
    system = bytearray(struct.pack("<4I", 0x55EE73AA, 0xE35EBDDB, 4, len(PARTITIONS)))
    user = bytearray(struct.pack("<4I", 0xAA7D1B9A, 0x1F7D48BC, 4, len(PARTITIONS)))
    offset = 0
    for name, size, fixed in PARTITIONS:
        size_kib = size * BLOCK // 1024
        image_kib = size_kib // 2 if fixed else size_kib
        padding_kib = size_kib - image_kib
        system.extend(struct.pack("<16sIII", name.encode(), offset, size, 0x0000FFFF))
        user.extend(struct.pack("<16sIII", name.encode(), image_kib, padding_kib, 0xFF00FFFF))
        offset += size
    # The target stores 32 entries in each table before the erased padding.
    table_size = 16 + 32 * 28
    assert offset * BLOCK <= 256 * 1024 * 1024
    return padded(system.ljust(table_size, b"\0"), PAGE), padded(user.ljust(table_size, b"\0"), PAGE)


def generate():
    system, user = tables()
    copies = []
    for age in (0, 1):
        header = padded(struct.pack("<4I", 0xFE569FAC, 0xCD7F127A, 4, age), PAGE)
        content = header + system + user
        footer = padded(struct.pack("<4I", 0x9D41BEA1, 0xF1DED2EA, 1, crc32(content)), PAGE)
        copies.append(padded(content + footer, BLOCK))
    return b"".join(copies)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compare", type=Path, help="Require byte-for-byte match with the audited expanded table")
    args = parser.parse_args()
    image = generate()
    if args.compare and args.compare.read_bytes() != image:
        raise ValueError("Generated MIBIB differs from audited table")
    with args.output.open("xb") as stream:
        stream.write(image)
    print(f"{hashlib.sha256(image).hexdigest()}  {args.output.name}")


if __name__ == "__main__":
    main()
