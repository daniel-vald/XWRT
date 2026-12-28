#!/usr/bin/env python3
"""Add a local APK dependency lock for the packages present in a firmware image."""

import argparse
import json
from pathlib import Path
import subprocess


FIRMWARE_LOCK = ".xwrt-firmware"


def installed_versions(apk):
    records = json.loads(subprocess.check_output([
        *apk, "query", "--from", "system", "--installed",
        "--fields", "name,version", "--format", "json", "*",
    ]))
    return {entry["name"]: entry["version"] for entry in records}


def lock_firmware(root, binary):
    apk = [
        binary, "--root", str(root), "--repositories-file", "/dev/null",
        "--no-network", "--cache=no", "--logfile=no",
    ]
    versions = installed_versions(apk)
    if "kernel" not in versions:
        raise ValueError(f"No installed kernel in {root}")
    if FIRMWARE_LOCK in versions:
        raise ValueError(f"Firmware package lock already present in {root}")

    lock_path = root / "lib/apk/db/lock"
    had_lock = lock_path.exists()
    dependencies = [f"{name}={version}" for name, version in sorted(versions.items())]
    subprocess.run([
        *apk, "add", "--scripts=no", "--commit-hooks=no",
        "--virtual", f"{FIRMWARE_LOCK}=1", *dependencies,
    ], check=True)
    if not had_lock:
        lock_path.unlink(missing_ok=True)

    if installed_versions(apk) != {**versions, FIRMWARE_LOCK: "1"}:
        raise ValueError(f"APK changed installed firmware packages in {root}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--apk", type=Path, required=True)
    args = parser.parse_args()
    lock_firmware(args.root.resolve(), str(args.apk.resolve()))
