#!/usr/bin/env python3
"""Merge the selected upstream source changes into an already staged XWRT tree."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def merge(tree, base, upstream, paths):
    def git(*args):
        return subprocess.check_output(["git", "-C", tree, *args])

    changes = git("diff", "--diff-filter=AM", "--name-only", "-z", base, upstream, "--", *paths)
    for name in filter(None, changes.decode().split("\0")):
        path = tree / name
        newer = git("show", f"{upstream}:{name}")
        result = subprocess.run(["git", "-C", tree, "show", f"{base}:{name}"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if not path.exists():
            if result.returncode:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(newer)
            else:
                print(f"Keep XWRT removal: {name}")
            continue
        ours = path.read_bytes()
        if ours == newer:
            continue
        if result.returncode:
            print(f"Keep existing XWRT addition: {name}")
            continue
        old = result.stdout
        if ours == old:
            path.write_bytes(newer)
            continue
        if newer == old:
            continue
        with TemporaryDirectory(prefix="xwrt-merge-") as directory:
            ancestor = Path(directory) / "base"
            other = Path(directory) / "upstream"
            ancestor.write_bytes(old)
            other.write_bytes(newer)
            merged = subprocess.run(["git", "merge-file", "-p", path, ancestor, other],
                                    stdout=subprocess.PIPE)
        if merged.returncode:
            print(f"Keep XWRT version after upstream conflict: {name}")
        else:
            path.write_bytes(merged.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("base")
    parser.add_argument("upstream")
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    merge(args.tree.resolve(), args.base, args.upstream, args.paths)
