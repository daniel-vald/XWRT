"""Image helpers for Xiaomi BE10000 sysupgrade."""

import hashlib
import io
import json
import shutil
import subprocess
import tarfile

BOARD = "xiaomi,be10000"
TAR_BOARD = "xiaomi_be10000"


def run(*args, capture=True):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE if capture else None).stdout


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(image, expected_sha, board, destination):
    require(sha256(image) == expected_sha, f"Unexpected SHA-256 for {image}")
    destination.mkdir()
    with tarfile.open(image, "r:") as archive:
        for name in ("CONTROL", "kernel", "root"):
            member = archive.getmember(f"sysupgrade-{board}/{name}")
            require(member.isfile(), f"Expected a regular file for {member.name}")
            with archive.extractfile(member) as source, (destination / name).open("wb") as target:
                shutil.copyfileobj(source, target)
    require((destination / "CONTROL").read_text() == f"BOARD={board}\n", f"Bad CONTROL for {board}")


def package(base, kernel, root, timestamp, output, release=None):
    directory = f"sysupgrade-{TAR_BOARD}"
    with tarfile.open(output, "w", format=tarfile.GNU_FORMAT) as archive:
        entry = tarfile.TarInfo(directory)
        entry.type = tarfile.DIRTYPE
        entry.mode = 0o755
        entry.mtime = timestamp
        archive.addfile(entry)
        for name, file in (("CONTROL", io.BytesIO(f"BOARD={TAR_BOARD}\n".encode())),
                           ("kernel", kernel.open("rb")), ("root", root.open("rb"))):
            with file:
                entry = tarfile.TarInfo(f"{directory}/{name}")
                entry.size = file.seek(0, 2)
                entry.mtime = timestamp
                file.seek(0)
                archive.addfile(entry, file)
    metadata = json.loads(run("fwtool", "-i", "-", base))
    metadata["supported_devices"] = [BOARD]
    metadata["version"]["board"] = TAR_BOARD
    if release is not None:
        metadata["version"].update(release)
    subprocess.run(["fwtool", "-I", "-", output], input=json.dumps(metadata).encode() + b"\n", check=True)
    require(json.loads(run("fwtool", "-i", "-", output)) == metadata, "Invalid final fwtool metadata")
