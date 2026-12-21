#!/usr/bin/env python3
"""Wrap a BE10000 SquashFS with a NAND FIT and sign it."""

import argparse
import os
from pathlib import Path
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_base import TAR_BOARD, package, require, sha256, unpack
from build_xwrt import sign


BASE_SHA256 = "c001c52395aafd87656af6ed2fdba5f4c5c0a15469ed4cd608ce2d2c04a45ae9"


def build(args):
    require(not args.output.exists(), f"Output already exists: {args.output}")
    require(1 <= args.ota_build <= 999999 and (args.ota_build == 1 or args.ota_revision is not None),
            "Invalid OTA build")
    require((args.secret_key.stat().st_mode & 0o077) == 0, "Signing key must be private")
    with args.rootfs.open("rb") as stream:
        require(stream.read(4) == b"hsqs", "Root filesystem must be SquashFS")
    if args.kernel is not None:
        with args.kernel.open("rb") as stream:
            require(stream.read(4) == b"\xd0\x0d\xfe\xed", "Kernel must be a FIT")
    with tempfile.TemporaryDirectory(prefix=".xwrt-nand-", dir=args.output.parent) as temp:
        work = Path(temp)
        base = work / "base"
        unpack(args.base, args.base_sha256, TAR_BOARD, base)
        with tarfile.open(args.base) as archive:
            timestamp = archive.getmember(f"sysupgrade-{TAR_BOARD}/kernel").mtime
        image = work / "sysupgrade.bin"
        release = {"version": args.release_version} if args.release_version is not None else {}
        if args.ota_revision is not None:
            require(1 <= args.ota_revision <= 999999, "Invalid OTA revision")
            release.update(ota_revision=args.ota_revision, ota_build=args.ota_build, ota_variant="public")
        package(args.base, args.kernel or base / "kernel", args.rootfs, timestamp, image, release=release or None)
        sign(image, args.secret_key, args.public_key, args.certificate, work)
        os.link(image, args.output)
    print(f"{sha256(args.output)}  {args.output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("base", "rootfs", "output"):
        parser.add_argument(argument, type=Path)
    for argument in ("secret-key", "public-key", "certificate"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    parser.add_argument("--base-sha256", default=BASE_SHA256, help="Expected SHA-256 of the NAND input image")
    parser.add_argument("--kernel", type=Path, help="Use a replacement NAND FIT from the build")
    parser.add_argument("--release-version", help="Version to write to the sysupgrade metadata")
    parser.add_argument("--ota-revision", type=int, help="Internal revision of the OTA image")
    parser.add_argument("--ota-build", type=int, default=1, help="Build number within the OTA revision")
    build(parser.parse_args())
