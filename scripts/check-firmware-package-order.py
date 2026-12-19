#!/usr/bin/env python3
"""Gate for P-176: the vendored platform package must win PACKAGES_PATH.

`board.toml [firmware].packages` is handed to EDK II as the PACKAGES_PATH order,
and when two roots carry a package with the same name the first one wins without
any warning. `{uefi}/Platforms/Xiaomi` carries this repository's UniXNUPkg,
including the initrd tracing added here; `{tree}/package` stages the framework
repository's older copy, whose UniXNURamDiskDxe publishes the initrd differently.

On 2026-11-13 `{tree}/package` came first, so every rebuilt FD compiled the old
driver and stopped at `UNIXNU: config: no boot entry found` while an untouched
2026-11-11 FD still booted. The fix was a reordering, which is invisible in a
diff review and silently undoable, so it is checked here.

Usage:
    python3 scripts/check-firmware-package-order.py [--board board.toml]
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VENDORED = "{uefi}/Platforms/Xiaomi"
STAGED = "{tree}/package"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--board", default=str(REPO / "board.toml"))
    args = parser.parse_args()

    board_path = Path(args.board)
    if not board_path.is_file():
        print(f"FAIL: no board file at {board_path}")
        return 1
    board = tomllib.loads(board_path.read_text(encoding="utf-8"))
    packages = board.get("firmware", {}).get("packages")
    if not isinstance(packages, list):
        print(f"FAIL: {board_path.name} has no [firmware].packages list")
        return 1

    problems: list[str] = []
    for entry in (VENDORED, STAGED):
        if entry not in packages:
            problems.append(f"{entry} is missing from [firmware].packages")
    if problems:
        for problem in problems:
            print(f"  FAIL {problem}")
        print("\nconclusion: FAIL")
        return 1

    vendored_at = packages.index(VENDORED)
    staged_at = packages.index(STAGED)
    if vendored_at > staged_at:
        print(f"  FAIL {STAGED} is at {staged_at}, before {VENDORED} at {vendored_at}: "
              "the staged framework copy of UniXNUPkg wins and the FD loses the "
              "initrd tracing (P-176)")
        print("\nconclusion: FAIL")
        return 1

    print(f"  OK {VENDORED} at {vendored_at} precedes {STAGED} at {staged_at} "
          f"({len(packages)} package roots)")
    print("\nconclusion: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
