#!/usr/bin/env python3
"""Build the ath12k board-2.bin from the three factory RC01 radio BDFs."""

import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile

from build_factory import DATA_OFFSET, MIN_IO, PEB, crc_ok
from verify_artifacts import require


BOARD_MAGIC = b"QCA-ATH12K-BOARD\0\0\0\0"
BASE_HASH = "5e57e56f3085b6dca60bfd6da6a145306ae0cc3c84e467c33150759a33491f45"
STOCK_BOARD_HASH = "cb65ed04671c62a8cde0961cc7f7c262269fe2a103662904bd7e17ed408218a6"
STOCK_HASHES = {
    "ef270955795d9e4467d5d89cbdf65ffd21d64107920eaf479651e8e021381a38",
    "03b8cdb233df0e8deeec8fd5683482063de69363bc2f49fac3cc0cb14ae55606",
}
STOCK_DIRECTORY = "lib/firmware/IPQ9574/WIFI_FW/qcn9224"
# UCI radio order: lower 5 GHz, upper 5 GHz, 2.4 GHz.
RADIOS = (
    (4, 100352, "d3f213baef72d9275e99c65f0a920141dddc22cd056652b2bfa5eefc31d3cf78"),
    (2, 100352, "e36e0f026868003d26ce739da3fdcb89f0645279ee9ab507be221f34f4c976f5"),
    (1, 63488, "84520ab7f5bf46157f9e185fcf35aa2f49c00297a35aa6262c8c01fa1dbaeff0"),
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def extract_stock_rootfs(image, output):
    data = image.read_bytes()
    require(sha256(data) in STOCK_HASHES, "Unexpected MiWiFi RC01 image")
    require(data[:4] == b"HDR1" and data[0x304:0x308] == b"UBI#", "Unexpected Xiaomi image format")
    blocks = {}
    for offset in range(0x304, len(data) - PEB + 1, PEB):
        peb = data[offset:offset + PEB]
        ec = peb[:64]
        vid = peb[MIN_IO:MIN_IO + 64]
        require(ec[:5] == b"UBI#\x01" and crc_ok(ec), "Invalid stock UBI EC header")
        require(vid[:5] == b"UBI!\x01" and crc_ok(vid), "Invalid stock UBI VID header")
        require(struct.unpack_from(">II", ec, 16) == (MIN_IO, DATA_OFFSET), "Unexpected stock NAND geometry")
        volume, number = struct.unpack_from(">II", vid, 8)
        if volume == 1:
            require(vid[5] == 1 and number not in blocks, "Invalid stock rootfs volume block")
            blocks[number] = peb[DATA_OFFSET:]
    require(blocks and set(blocks) == set(range(len(blocks))), "Incomplete stock rootfs volume")
    with output.open("wb") as stream:
        for number in range(len(blocks)):
            stream.write(blocks[number])
    with output.open("rb") as stream:
        require(stream.read(4) == b"hsqs", "Stock rootfs is not SquashFS")


def stock_records(image, work):
    root = work / "stock-rootfs.squashfs"
    extract_stock_rootfs(image, root)
    records = {}
    for board_id, size, digest in RADIOS:
        name = f"{STOCK_DIRECTORY}/bdwlan.b{board_id:04x}"
        payload = subprocess.check_output(("unsquashfs", "-cat", root, name))
        require(len(payload) == size and sha256(payload) == digest, f"Unexpected stock BDF for board ID {board_id}")
        records[board_id] = payload
    return records


def tlvs(data):
    offset = 0
    while offset < len(data):
        require(len(data) - offset >= 8, "Truncated BDF header")
        kind, length = struct.unpack_from("<II", data, offset)
        offset += 8
        end = offset + length
        padded_end = (end + 3) & ~3
        require(padded_end <= len(data), "Truncated BDF data")
        require(not any(data[end:padded_end]), "Nonzero BDF padding")
        yield kind, data[offset:end]
        offset = padded_end


def tlv(kind, data):
    return struct.pack("<II", kind, len(data)) + data + bytes((-len(data)) % 4)


def board_names(board_id):
    name = f"bus=pci,qmi-chip-id=0,qmi-board-id={board_id}".encode()
    return (name, name + b",variant=Xiaomi-BE10000")


def parse_board(data):
    require(data.startswith(BOARD_MAGIC), "Invalid ath12k BDF magic")
    records = {}
    for kind, entry in tlvs(data[len(BOARD_MAGIC):]):
        fields = list(tlvs(entry))
        require(kind == 0 and [field[0] for field in fields] == [0, 1], "Unexpected ath12k BDF entry")
        name, payload = fields[0][1], fields[1][1]
        require(name not in records, "Duplicate ath12k BDF name")
        records[name] = payload
    require(set(records) == {name for board_id, _, _ in RADIOS for name in board_names(board_id)},
            "Unexpected BE10000 BDF variants")
    for board_id, size, _ in RADIOS:
        plain, variant = board_names(board_id)
        require(len(records[plain]) == size and records[plain] == records[variant],
                f"Invalid base BDF for board ID {board_id}")
    return records


def encode_board(records):
    return BOARD_MAGIC + b"".join(tlv(0, tlv(0, name) + tlv(1, payload)) for name, payload in records.items())


def build_stock_board(base, stock):
    require(sha256(base) == BASE_HASH, "Unexpected XWRT base BDF")
    records = parse_board(base)
    require(encode_board(records) == base, "Base BDF failed round-trip verification")
    for board_id, _, _ in RADIOS:
        for name in board_names(board_id):
            records[name] = stock[board_id]
    data = encode_board(records)
    require(parse_board(data) == records and sha256(data) == STOCK_BOARD_HASH, "Generated BDF failed verification")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_board", type=Path)
    parser.add_argument("stock_image", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bdf-", dir=args.output.parent) as temp:
        stock = stock_records(args.stock_image, Path(temp))
        args.output.write_bytes(build_stock_board(args.base_board.read_bytes(), stock))


if __name__ == "__main__":
    main()
