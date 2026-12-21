#!/usr/bin/env python3
"""Install the rebuilt XWRT kernel and kmods into an extracted 26.12.16 ROM."""

import argparse
import hashlib
from pathlib import Path
import subprocess


BASE_KERNEL = "6.18.67"
KERNEL = "6.18.68"


def installed_packages(root):
    database = (root / "lib/apk/db/installed").read_text()
    packages = {}
    for record in database.strip().split("\n\n"):
        fields = dict(line.split(":", 1) for line in record.splitlines() if line[:2] in {"P:", "V:"})
        packages[fields["P"]] = fields["V"]
    return packages


def write_build_id(root):
    build_id = root / "etc/xwrt-build-id"
    digest = hashlib.sha256()
    for file in sorted(root.rglob("*"), key=lambda path: bytes(path.relative_to(root))):
        if file != build_id and file.is_file() and not file.is_symlink():
            with file.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            digest.update(f"{checksum}  ./{file.relative_to(root)}\n".encode())
    build_id.write_text(digest.hexdigest() + "\n")

def update_rom(root, package_dir, apk):
    original = installed_packages(root)
    if not original["kernel"].startswith(BASE_KERNEL + "~"):
        raise ValueError(f"Expected kernel {BASE_KERNEL} in {root}")

    replacements = []
    expected = original.copy()
    for name in sorted(original):
        if name != "kernel" and not name.startswith("kmod-"):
            continue
        matches = sorted(package_dir.glob(f"{name}-{KERNEL}*.apk"))
        if len(matches) != 1:
            raise ValueError(f"Expected one rebuilt APK for {name}, found {len(matches)}")
        package = matches[0]
        expected[name] = package.stem.removeprefix(name + "-")
        replacements.append(package)

    world = root / "etc/apk/world"
    settings = world.read_text()
    old_pin = f"kernel={original['kernel']}\n"
    if settings.count(old_pin) != 1:
        raise ValueError("Unexpected installed kernel constraint")

    lock = root / "lib/apk/db/lock"
    had_lock = lock.exists()
    subprocess.run([apk, "--root", root, "--repositories-file", "/dev/null", "--no-network",
                    "--cache=no", "--logfile=no", "--allow-untrusted", "add", "--scripts=no", "--commit-hooks=no",
                    *replacements],
                   check=True)
    if not had_lock:
        lock.unlink(missing_ok=True)
    actual = installed_packages(root)
    if actual != expected:
        changed = sorted(name for name in actual.keys() | expected.keys()
                         if actual.get(name) != expected.get(name))
        raise ValueError(f"Unexpected package changes: {', '.join(changed)}")
    world.write_text(settings.replace(old_pin, f"kernel={actual['kernel']}\n"))

    modules = root / "lib/modules"
    old_modules = modules / BASE_KERNEL
    if old_modules.is_dir() and not any(old_modules.iterdir()):
        old_modules.rmdir()
    if sorted(path.name for path in modules.iterdir()) != [KERNEL]:
        raise ValueError("Unexpected kernel modules directory after APK installation")

    write_build_id(root)
    print(f"Updated {len(replacements)} kernel packages in {root}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("packages", type=Path)
    parser.add_argument("--apk", default="apk")
    args = parser.parse_args()
    update_rom(args.root.resolve(), args.packages.resolve(), args.apk)


if __name__ == "__main__":
    main()
