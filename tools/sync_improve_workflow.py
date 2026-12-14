#!/usr/bin/env python3
"""Sync the portable improve-workflow package into its two practice clients."""

import argparse
from pathlib import Path
import shutil
import sys


ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "skills" / "improve-workflow"
WORKSPACE = ROOT / "practices" / "03-kompaniya" / "context-layer"
DESTINATIONS = (
    WORKSPACE / ".agents" / "skills" / "improve-workflow",
    WORKSPACE / ".claude" / "skills" / "improve-workflow",
)


def files_in(folder):
    if folder.is_symlink():
        raise ValueError(f"Refusing a symlinked package: {folder.relative_to(ROOT)}")
    if not folder.exists():
        return {}
    result = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Refusing a symlink: {path.relative_to(ROOT)}")
        if path.is_file():
            result[path.relative_to(folder)] = path.read_bytes()
    return result


def differences(expected, actual):
    return sorted(path for path in expected.keys() | actual.keys()
                  if expected.get(path) != actual.get(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check only; do not write files")
    args = parser.parse_args()
    source = files_in(CANONICAL)
    if Path("SKILL.md") not in source or Path("README.md") not in source:
        raise ValueError("Canonical package must contain SKILL.md and README.md")
    actual = {destination: files_in(destination) for destination in DESTINATIONS}
    mismatch = False
    for destination in DESTINATIONS:
        changed = differences(source, actual[destination])
        if not changed:
            continue
        mismatch = True
        if args.check:
            for path in changed:
                print(f"DIFF: {(destination / path).relative_to(ROOT)}")
            continue
        destination.mkdir(parents=True, exist_ok=True)
        for path in changed:
            target = destination / path
            if path in source:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(CANONICAL / path, target)
            else:
                target.unlink()
        for directory in sorted((path for path in destination.rglob("*") if path.is_dir()),
                                key=lambda path: len(path.parts), reverse=True):
            if not any(directory.iterdir()):
                directory.rmdir()
        print(f"SYNCED: {destination.relative_to(ROOT)} ({len(changed)} files)")
    if args.check and mismatch:
        return 1
    for destination in DESTINATIONS:
        if differences(source, files_in(destination)):
            raise ValueError(f"Sync verification failed: {destination.relative_to(ROOT)}")
    print(f"PASS: canonical improve-workflow and both client copies match ({len(source)} files each)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
