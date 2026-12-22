#!/usr/bin/env python3
"""Prepare the recovery root with the same package exclusions as the R17 RAM FIT."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from update_rom import installed_packages, write_build_id


# Keep the NAND installation complete. Exclude only the Fail2ban/Python stack
# absent from the pinned recovery FIT, to fit within the RC01 U-Boot limit.
NAND_ONLY = {
    "fail2ban", "libbz2-1.0", "libffi", "libpython3-3.14", "libsqlite3-0", "libzstd",
    "python3-base", "python3-ctypes", "python3-light", "python3-logging",
    "python3-sqlite3", "python3-urllib",
}


def prepare(nand, recovery, apk):
    before = installed_packages(nand)
    if not NAND_ONLY <= before.keys():
        raise ValueError(f"Missing NAND packages: {sorted(NAND_ONLY - before.keys())}")
    if recovery.exists():
        raise FileExistsError(recovery)
    subprocess.run(["cp", "-a", nand, recovery], check=True)

    lock = recovery / "lib/apk/db/lock"
    had_lock = lock.exists()
    subprocess.run([apk, "--root", recovery, "--repositories-file", "/dev/null",
                    "--no-network", "--cache=no", "--logfile=no", "del", "--scripts=no",
                    "--commit-hooks=no", *sorted(NAND_ONLY)], check=True)
    if not had_lock:
        lock.unlink(missing_ok=True)
    expected = {name: version for name, version in before.items() if name not in NAND_ONLY}
    actual = installed_packages(recovery)
    if actual != expected:
        raise ValueError("Unexpected recovery package selection")

    for path in (recovery / "etc/rc.d").iterdir():
        if path.is_symlink() and os.readlink(path) == "../init.d/fail2ban":
            path.unlink()
    write_build_id(recovery)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nand_root", type=Path)
    parser.add_argument("recovery_root", type=Path)
    parser.add_argument("--apk", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.nand_root.resolve(), args.recovery_root.resolve(), args.apk.resolve())
