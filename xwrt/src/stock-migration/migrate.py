#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Back up a stock RC01 and run XWRT's bootloader installer through SSH."""

import argparse
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import shlex
import struct
import subprocess
import tempfile


KIT = Path(__file__).resolve().parent
BOOTLOADER = "XWRT_XR10000_UBOOT.bin"
MIBIB = "XWRT_XR10000_MIBIB.bin"
FACTORY = "XWRT_XR10000_FACTORY.bin"
# These partitions must still match the original backup before conversion.
IDENTITY_PARTS = (2, 3, 4, 17, 18, 19, 20, 23, 26)
MTD_LINE = re.compile(r'mtd(\d+):\s+([0-9a-f]+)\s+([0-9a-f]+)\s+"([^"\n]+)"', re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class SSH:
    def __init__(self, address):
        self.target = f"root@{ipaddress.IPv4Address(address)}"
        self.temp = None
        self.socket = None
        self.options = []

    def __enter__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="xwrt-ssh-", dir="/tmp")
        self.socket = str(Path(self.temp.name) / "s")
        self.options = ["ssh", "-S", self.socket, "-o", "BatchMode=yes"]
        try:
            subprocess.run(["ssh", "-M", "-N", "-f", "-S", self.socket,
                            "-o", "ControlPersist=120", self.target], check=True)
        except BaseException:
            self.temp.cleanup()
            raise
        return self

    def __exit__(self, *_):
        subprocess.run([*self.options, "-O", "exit", self.target], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=False)
        self.temp.cleanup()

    def run(self, command, **options):
        return subprocess.run([*self.options, self.target, command], check=True, **options)

    def text(self, command):
        return self.run(command, stdout=subprocess.PIPE).stdout.decode().strip()

    def send(self, path, remote):
        with path.open("rb") as stream:
            self.run(f"umask 077; cat > {shlex.quote(remote)}", stdin=stream)


def verify_kit():
    entries = {}
    for line in (KIT / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        require(name == Path(name).name and re.fullmatch(r"[0-9a-f]{64}", expected), "Invalid kit manifest")
        require(name not in entries, "Duplicate kit manifest entry")
        path = KIT / name
        require(path.is_file() and sha256(path) == expected, f"Kit SHA-256 mismatch: {name}")
        entries[name] = expected
    require({MIBIB, BOOTLOADER, FACTORY, "preflight.sh", "install.sh"} <= entries.keys(),
            "Kit is missing an installation file")


def stock_layout(ssh):
    with (KIT / "preflight.sh").open("rb") as source:
        ssh.run("sh -s -- --layout-only", stdin=source)
    listing = ssh.text("cat /proc/mtd")
    raw = []
    for index_text, size_text, erase_text, name in MTD_LINE.findall(listing):
        index = int(index_text)
        if index >= 30:
            continue
        size = int(size_text, 16)
        erase = int(erase_text, 16)
        directory = f"/sys/class/mtd/mtd{index}"
        values = ssh.text(f'for key in type size writesize oobsize bad_blocks; do cat {directory}/"$key" || exit 1; done').splitlines()
        require(len(values) == 5 and values[0] == "nand" and int(values[1]) == size,
                f"Invalid raw NAND partition: {index}")
        page, oob, bad_blocks = map(int, values[2:])
        require(erase == 131072 and page == 2048 and size % page == 0 and oob > 0,
                f"Unexpected NAND geometry: {index}")
        raw.append({"index": index, "name": name, "size": size, "erase": erase, "page": page,
                    "oob": oob, "bad_blocks": bad_blocks})
    require([part["index"] for part in raw] == list(range(30)), "Incomplete or unexpected stock partition list")
    return listing, raw


def dump(ssh, partition, raw, path):
    index = partition["index"]
    options = "--noecc --oob --bb=dumpbad" if raw else "--omitoob --bb=padbad"
    expected_size = partition["size"]
    if raw:
        expected_size += partition["size"] // partition["page"] * partition["oob"]
    temporary = path.with_suffix(path.suffix + ".part")
    with temporary.open("xb") as stream:
        ssh.run(f"nanddump --quiet {options} -f - /dev/mtd{index}", stdout=stream)
    require(temporary.stat().st_size == expected_size, f"Incomplete NAND dump: {path.name}")
    temporary.rename(path)
    return {"file": path.name, "bytes": expected_size, "sha256": sha256(path)}


def backup(ssh, target):
    listing, partitions = stock_layout(ssh)
    target.mkdir(mode=0o700)
    (target / "proc-mtd.txt").write_text(listing + "\n")
    for partition in partitions:
        index = partition["index"]
        print(f"Backing up mtd{index} ({partition['name']})", flush=True)
        partition["data"] = dump(ssh, partition, False, target / f"mtd{index}.data.bin")
        partition["raw"] = dump(ssh, partition, True, target / f"mtd{index}.raw.bin")
    manifest = {"device": "RC01", "partitions": partitions}
    (target / "backup.json").write_text(json.dumps(manifest, indent=2) + "\n")
    verify_backup(target)
    print(f"Verified backup: {target}")


def verify_backup(path):
    manifest = json.loads((path / "backup.json").read_text())
    require(manifest.get("device") == "RC01", "Backup model differs")
    parts = manifest["partitions"]
    require([p["index"] for p in parts] == list(range(30)), "Incomplete NAND backup")
    for part in parts:
        for profile in ("data", "raw"):
            entry = part[profile]
            index = part["index"]
            name = f"mtd{index}.{profile}.bin"
            size = part["size"]
            if profile == "raw":
                size += size // part["page"] * part["oob"]
            require(entry["file"] == name and entry["bytes"] == size, "Invalid backup record")
            source = path / name
            require(source.is_file() and source.stat().st_size == size and sha256(source) == entry["sha256"],
                    f"Corrupted backup file: {name}")
    return parts


def check_primary_bootloader(backup_path):
    """Stop when a recognized Qualcomm bootconfig selects the other APPSBL."""
    records = []
    for index in (3, 4):
        image = (backup_path / f"mtd{index}.data.bin").read_bytes()
        recognized = False
        for offset in range(0, len(image) - 335, 2048):
            magic, age, count = struct.unpack_from("<III", image, offset)
            if magic not in (0xA3A2A1A0, 0xA3A2A1A1) or count > 16:
                continue
            if struct.unpack_from("<I", image, offset + 332)[0] != 0xB3B2B1B0:
                continue
            recognized = True
            for i in range(count):
                name, slot = struct.unpack_from("<16sI", image, offset + 12 + 20 * i)
                if name.split(b"\0", 1)[0].lower() == b"0:appsbl":
                    records.append((age, slot))
        require(recognized or image == b"\xff" * len(image),
                f"Unrecognized BOOTCONFIG partition mtd{index}; stop")
    if records:
        latest = max(age for age, _ in records)
        require(all(slot == 0 for age, slot in records if age == latest), "Bootconfig selects backup APPSBL; stop")


def install(ssh, backup_path, apply):
    verify_kit()
    saved = verify_backup(backup_path)
    check_primary_bootloader(backup_path)
    _, current = stock_layout(ssh)
    for old, new in zip(saved, current):
        require(all(old[key] == new[key] for key in ("index", "name", "size", "erase", "page", "oob", "bad_blocks")),
                "Current NAND does not match backup geometry")
    remote = ssh.text("umask 077; mktemp -d /tmp/xwrt-stock.XXXXXX")
    require(re.fullmatch(r"/tmp/xwrt-stock\.[a-zA-Z0-9]+", remote), "Unexpected SSH staging path")
    try:
        for name in (MIBIB, BOOTLOADER, "preflight.sh", "install.sh"):
            ssh.send(KIT / name, f"{remote}/{name}")
        records = "".join(f"{saved[index]['data']['sha256']}  mtd{index}\n" for index in IDENTITY_PARTS)
        ssh.run(f"umask 077; cat > {remote}/backup-checks.txt", input=records.encode())
        flag = "--apply-XWRT-RC01" if apply else "--check"
        ssh.run(f"sh {remote}/install.sh {remote} {flag}")
    finally:
        # On an unsuccessful write, retain uploaded files in RAM for recovery.
        if not apply:
            ssh.run(f"rm -r -- {remote}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("backup", "check", "install"):
        command = sub.add_parser(action)
        command.add_argument("address", help="Stock router IPv4 address, for example 192.168.31.1")
        if action != "check":
            command.add_argument("backup", type=Path, help="Local backup directory")
        if action == "install":
            command.add_argument("--apply", action="store_true", help="Write the bootloader partitions after every check")
    args = parser.parse_args()
    if args.action == "check":
        verify_kit()
    with SSH(args.address) as ssh:
        if args.action == "backup":
            backup(ssh, args.backup)
        elif args.action == "check":
            stock_layout(ssh)
        else:
            install(ssh, args.backup, args.apply)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"STOP: {error}") from error
