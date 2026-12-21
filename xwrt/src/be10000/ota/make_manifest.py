#!/usr/bin/env python3
"""Sign the OTA manifest for an XWRT release ZIP."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile


BOARD = "xiaomi,be10000"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "secret_key", "public_key", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.secret_key.stat().st_mode & 0o077:
        raise ValueError("Signing key must be private")
    filename = re.fullmatch(r"XWRT_(\d{2}\.\d{2}\.\d{2}_XR10000)\.zip", args.archive.name)
    if filename is None:
        raise ValueError("Unexpected XWRT public archive name")
    version = filename[1]
    manifest = args.output / "XWRT-OTA.json"
    signature = args.output / "XWRT-OTA.json.sig"
    if manifest.exists() or signature.exists():
        raise FileExistsError("OTA manifest or signature already exists")
    with tempfile.TemporaryDirectory(prefix="ota-manifest-", dir=args.output) as directory:
        work = Path(directory)
        with zipfile.ZipFile(args.archive) as archive:
            expected = f"XWRT_{version}.bin"
            if sorted(archive.namelist()) != sorted((expected, "SHA256SUMS")):
                raise ValueError("Unexpected XWRT public archive members")
            image = Path(archive.extract(expected, work))
            image_sha = digest(image)
            if archive.read("SHA256SUMS").decode().split() != [image_sha, expected]:
                raise ValueError("The inner image checksum did not match")
        certificate = work / "image.ucert"
        payload = work / "payload.bin"
        with payload.open("wb") as stream:
            subprocess.run(["fwtool", "-T", "-s", certificate, image], stdout=stream, check=True)
        subprocess.run(["ucert", "-V", "-p", args.public_key, "-c", certificate,
                        "-m", payload], check=True)
        metadata = json.loads(subprocess.check_output(["fwtool", "-i", "-", image]))
        release = metadata["version"]
        revision = release.get("ota_revision")
        if (metadata.get("supported_devices") != [BOARD] or release.get("dist") != "XWRT"
                or release.get("version") != version or release.get("ota_variant") != "public"
                or type(revision) is not int or not 1 <= revision <= 999999):
            raise ValueError("Image lacks matching OTA metadata")

        candidate = work / manifest.name
        candidate_sig = work / signature.name
        candidate.write_text(json.dumps({
            "schema": 1,
            "board": BOARD,
            "variant": release["ota_variant"],
            "version": version,
            "revision": revision,
            "archive_size": args.archive.stat().st_size,
            "archive_sha256": digest(args.archive),
            "image_size": image.stat().st_size,
            "image_sha256": image_sha,
        }, indent=2) + "\n")
        subprocess.run(["usign", "-S", "-m", candidate, "-s", args.secret_key, "-x", candidate_sig], check=True)
        subprocess.run(["usign", "-V", "-m", candidate, "-p", args.public_key, "-x", candidate_sig], check=True)
        candidate_sig.rename(signature)
        candidate.rename(manifest)
    print(f"XWRT_{version}-R{revision}")


if __name__ == "__main__":
    main()
