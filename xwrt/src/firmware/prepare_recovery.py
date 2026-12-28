#!/usr/bin/env python3
"""Build a dependency-checked recovery root from the R20 NAND installation."""
import argparse
import os
from pathlib import Path
import subprocess

from update_rom import installed_packages, write_build_id


EXCLUDE = {
    "adguardhome", "luci-app-openclash", "mihomo", "luci-app-mihome",
    "mihome", "mi-home", "luci-app-mi-home", "xiaomi-home", "luci-app-xiaomi-home",
    "fail2ban", "libbz2-1.0", "libffi", "libpython3-3.14", "libsqlite3-0", "libzstd",
    "python3-base", "python3-ctypes", "python3-light", "python3-logging",
    "python3-sqlite3", "python3-urllib",
}
SERVICE_NAMES = {"adguardhome", "openclash", "mihomo", "mihome", "mi-home", "xiaomi-home", "fail2ban"}
RECOVERY_TOOLS = {
    "apk-mbedtls", "block-mount", "dropbear", "e2fsprogs", "ethtool-full", "mtd",
    "kmod-fs-ext4", "kmod-usb-storage", "kmod-usb-storage-uas", "luci-nginx",
    "ucert", "xwrt-home",
}
FIRMWARE_LOCK = ".xwrt-firmware"


def prepare(nand, recovery, apk, firmware_lock=None):
    before = installed_packages(nand)
    excluded = EXCLUDE.intersection(before)
    if not {"luci-app-openclash", "mihomo", "adguardhome"} <= excluded:
        raise ValueError("The NAND root is missing expected application packages")
    if FIRMWARE_LOCK in before:
        if firmware_lock is None:
            raise ValueError("The NAND image has a firmware package lock")
        excluded.add(FIRMWARE_LOCK)
    if recovery.exists():
        raise FileExistsError(recovery)
    subprocess.run(["cp", "-a", nand, recovery], check=True)

    lock = recovery / "lib/apk/db/lock"
    had_lock = lock.exists()
    subprocess.run([apk, "--root", recovery, "--repositories-file", "/dev/null",
                    "--no-network", "--cache=no", "--logfile=no", "del", "--scripts=no",
                    "--commit-hooks=no", *sorted(excluded)], check=True)
    if not had_lock:
        lock.unlink(missing_ok=True)

    actual = installed_packages(recovery)
    expected = {name: version for name, version in before.items() if name not in excluded}
    if actual != expected:
        raise ValueError(f"Unexpected recovery package selection: retained {sorted(actual.keys() - expected.keys())}, "
                         f"removed {sorted(expected.keys() - actual.keys())}")
    if not RECOVERY_TOOLS <= actual.keys():
        raise ValueError(f"Missing recovery tools: {sorted(RECOVERY_TOOLS - actual.keys())}")

    for link in (recovery / "etc/rc.d").iterdir():
        if link.is_symlink() and Path(os.readlink(link)).name in SERVICE_NAMES:
            link.unlink()

    for item in ("opt/AdGuardHome/AdGuardHome", "etc/openclash/core/clash_meta",
                 "usr/share/openclash/ui", "etc/init.d/openclash"):
        if (recovery / item).exists():
            raise ValueError(f"Unexpected application file in recovery: {item}")
    if firmware_lock is not None:
        subprocess.run([firmware_lock, recovery, "--apk", apk], check=True)
    write_build_id(recovery)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nand_root", type=Path)
    parser.add_argument("recovery_root", type=Path)
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--firmware-lock", type=Path)
    args = parser.parse_args()
    prepare(args.nand_root.resolve(), args.recovery_root.resolve(), args.apk.resolve(), args.firmware_lock)
