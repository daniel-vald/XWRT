#!/usr/bin/env python3
"""Verify that the entire module catalog has the same kernel dependency."""

import json
from pathlib import Path
import sys


def verify(index: Path, version: str) -> None:
    packages = json.loads(index.read_text())["packages"]
    if not packages:
        raise ValueError("Empty kernel module index")

    has_r8152_firmware = False
    for package in packages:
        name = package["name"]
        if name == "r8152-firmware":
            has_r8152_firmware = True
            continue
        kernel = [item for item in package.get("depends", []) if item.startswith("kernel")]
        if not name.startswith("kmod-") or kernel != [f"kernel={version}"]:
            raise ValueError(f"{name}: unexpected kernel dependency {kernel}")
    if not has_r8152_firmware:
        raise ValueError("Missing firmware dependency for kmod-usb-net-rtl8152")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), sys.argv[2])
