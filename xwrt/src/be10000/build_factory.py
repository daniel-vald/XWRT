#!/usr/bin/env python3
"""Convert an audited public XWRT sysupgrade to BE10000 U-Boot UBI."""

import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
import zipfile
import zlib

from verify_artifacts import extract_fit_payload, property_value, require, unpack


PEB = 131072
MIN_IO = 2048
DATA_OFFSET = 4096
LEB = PEB - DATA_OFFSET
ROOTFS_PEBS = 960
LAYOUT_ID = 0x7FFFEFFF
TABLE_RECORD = 172


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs).stdout


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def reserved(size):
    return (size + LEB - 1) // LEB


def crc_ok(record):
    return (zlib.crc32(record[:-4]) ^ 0xFFFFFFFF) == int.from_bytes(record[-4:], "big")


def verify_ubi(factory, kernel, root):
    """Check every EC, VID, volume table record and the complete two payloads."""
    expected = {0: kernel.read_bytes(), 1: root.read_bytes()}
    image = factory.read_bytes()
    count, remainder = divmod(len(image), PEB)
    require(count and not remainder, "Factory must contain whole NAND eraseblocks")
    # Two layout PEBs, a minimum 1 MiB data volume, and free space for UBI reserves.
    require(count + reserved(1048576) + 40 + 4 <= ROOTFS_PEBS, "Factory exceeds converted rootfs capacity")
    blocks = {0: {}, 1: {}, LAYOUT_ID: {}}
    sequence = None
    for pos in range(0, len(image), PEB):
        peb = image[pos:pos + PEB]
        ec, vid = peb[:64], peb[MIN_IO:MIN_IO + 64]
        require(ec[:5] == b"UBI#\x01" and crc_ok(ec), f"Invalid EC header at PEB {pos // PEB}")
        require(vid[:6] == b"UBI!\x01\x01" and crc_ok(vid), f"Invalid dynamic VID at PEB {pos // PEB}")
        vid_offset, data_offset, image_seq = struct.unpack_from(">III", ec, 16)
        require((vid_offset, data_offset) == (MIN_IO, DATA_OFFSET), "Unexpected NAND geometry")
        if sequence is None:
            sequence = image_seq
        require(image_seq == sequence and sequence, "Inconsistent UBI image sequence")
        volume, lnum = struct.unpack_from(">II", vid, 8)
        require(volume in blocks and lnum not in blocks[volume], "Unexpected or duplicate UBI volume block")
        require(vid[6] == 0 and vid[7] == (5 if volume == LAYOUT_ID else 0), "Unexpected VID flags")
        require(vid[20:36] == bytes(16), "Unexpected dynamic volume size or padding")
        blocks[volume][lnum] = peb[DATA_OFFSET:]

    layout = blocks[LAYOUT_ID]
    require(set(layout) == {0, 1} and layout[0] == layout[1], "UBI volume table copies disagree")
    expected_table = {
        0: (reserved(len(expected[0])), b"kernel", 0),
        1: (reserved(len(expected[1])), b"rootfs", 0),
        2: (reserved(1048576), b"rootfs_data", 1),
    }
    for index in range(128):
        start = index * TABLE_RECORD
        record = layout[0][start:start + TABLE_RECORD]
        require(crc_ok(record), f"Invalid volume table CRC for ID {index}")
        if index not in expected_table:
            require(record[:-4] == bytes(TABLE_RECORD - 4), f"Unexpected volume ID {index}")
            continue
        size, alignment, pad, kind, update, name_len = struct.unpack_from(">IIIBBH", record)
        wanted_size, name, flags = expected_table[index]
        require((size, alignment, pad, kind, update) == (wanted_size, 1, 0, 1, 0),
                f"Invalid volume parameters for ID {index}")
        require(name_len == len(name) and record[16:16 + name_len] == name and record[144] == flags,
                f"Invalid volume name or autoresize flag for ID {index}")

    for volume, source in expected.items():
        require(set(blocks[volume]) == set(range(reserved(len(source)))), "Missing or surplus payload blocks")
        payload = b"".join(blocks[volume][n] for n in range(len(blocks[volume])))
        require(payload[:len(source)] == source, f"Volume {volume} differs from signed sysupgrade")
        require(payload[len(source):] == b"\xff" * (len(payload) - len(source)), "Invalid UBI payload padding")
    print(f"UBI: {count} PEB, kernel {expected_table[0][0]} LEB, rootfs {expected_table[1][0]} LEB, "
          f"rootfs_data {expected_table[2][0]} LEB with autoresize")


def extract_public_zip(public_input, expected, work):
    require(sha256(public_input) == expected.lower(), "Public ZIP SHA-256 differs from approved release")
    name = public_input.stem + ".bin"
    image = work / name
    with zipfile.ZipFile(public_input) as archive:
        require(sorted(archive.namelist()) == sorted((name, "SHA256SUMS")), "Unexpected public ZIP members")
        image.write_bytes(archive.read(name))
        require(archive.read("SHA256SUMS").decode().split() == [sha256(image), name], "Public ZIP checksum mismatch")
    return image


def verify_public_image(image, public_key, work):
    with (work / "payload.bin").open("wb") as stream:
        run("fwtool", "-T", "-s", work / "image.ucert", image, stdout=stream)
    run("ucert", "-V", "-p", public_key.resolve(), "-c", work / "image.ucert", "-m", work / "payload.bin")
    version = unpack(image, work)
    with tarfile.open(image) as archive:
        epoch = archive.getmember("sysupgrade-xiaomi_be10000/kernel").mtime
    kernel, root = work / "kernel", work / "root"
    require(kernel.read_bytes()[:4] == b"\xd0\x0d\xfe\xed", "Kernel is not a FIT")
    require(root.read_bytes()[:4] == b"hsqs", "Root filesystem is not a SquashFS")
    require(property_value(kernel, "/configurations", "default") == b"config@al02-c4", "Unexpected FIT configuration")
    config = "/configurations/config@al02-c4"
    images = run("fdtget", "-l", kernel, "/images", stdout=subprocess.PIPE).splitlines()
    require(len(images) == 2, "Unexpected number of FIT images")
    extract_fit_payload(kernel, images, config, "kernel", work / "linux.compressed")
    dtb = work / "board.dtb"
    extract_fit_payload(kernel, images, config, "fdt", dtb)
    require(property_value(dtb, "/", "compatible").split()[0] == b"xiaomi,be10000", "Unexpected FIT board")
    require(b"xwrt,ram-test" not in run("fdtget", "-p", dtb, "/chosen", stdout=subprocess.PIPE).splitlines(),
            "Diagnostic RAM FIT cannot be installed in NAND")
    run("unsquashfs", "-s", root)
    print(f"Signed XWRT {version}, sysupgrade SHA-256 {sha256(image)}")
    return kernel, root, int(epoch)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_input", type=Path, help="Approved public sysupgrade image or release ZIP")
    parser.add_argument("factory", type=Path)
    checksum = parser.add_mutually_exclusive_group(required=True)
    checksum.add_argument("--zip-sha256", help="Expected SHA-256 of the approved public ZIP")
    checksum.add_argument("--sysupgrade-sha256", help="Expected SHA-256 of the signed public sysupgrade")
    parser.add_argument("--public-key", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true", help="Verify an existing factory against its approved input")
    args = parser.parse_args()
    args.factory = args.factory.resolve()
    if not args.verify_only:
        require(not args.factory.exists(), "Factory output already exists")
    with tempfile.TemporaryDirectory(prefix=".factory-", dir=args.factory.parent) as temp:
        work = Path(temp)
        if args.zip_sha256 is not None:
            image = extract_public_zip(args.public_input, args.zip_sha256, work)
        else:
            image = args.public_input
            require(sha256(image) == args.sysupgrade_sha256.lower(),
                    "Sysupgrade SHA-256 differs from approved input")
        kernel, root, epoch = verify_public_image(image, args.public_key, work)
        if args.verify_only:
            verify_ubi(args.factory, kernel, root)
        else:
            config = work / "ubinize.cfg"
            config.write_text(f"""[kernel]
mode=ubi
vol_id=0
vol_type=dynamic
vol_name=kernel
image={kernel}
[rootfs]
mode=ubi
vol_id=1
vol_type=dynamic
vol_name=rootfs
image={root}
[rootfs_data]
mode=ubi
vol_id=2
vol_type=dynamic
vol_name=rootfs_data
vol_size=1MiB
vol_flags=autoresize
""")
            candidate = work / "factory.bin"
            run("ubinize", "-o", candidate, "-p", str(PEB), "-m", str(MIN_IO), "-s", str(MIN_IO),
                "-O", str(MIN_IO), "-Q", str(epoch), config)
            verify_ubi(candidate, kernel, root)
            os.link(candidate, args.factory)
    print(f"{sha256(args.factory)}  {args.factory.name}")


if __name__ == "__main__":
    main()
