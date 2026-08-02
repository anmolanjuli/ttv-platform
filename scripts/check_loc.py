#!/usr/bin/env python3
"""Fail CI when any apps/ source file exceeds 300 non-empty lines.

Usage (from repo root):
  python scripts/check_loc.py
"""

from __future__ import annotations

import sys
from pathlib import Path

MAX_LINES = 300
EXTENSIONS = {".py", ".ts", ".tsx"}
SCAN_ROOTS = ("apps/api", "apps/web/src")
SKIP_DIR_NAMES = {
    ".venv",
    "node_modules",
    ".next",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    "coverage",
}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def count_non_empty_lines(path: Path) -> int:
    text = path.read_text(encoding="utf-8", errors="replace")
    return sum(1 for line in text.splitlines() if line.strip())


def should_skip(path: Path) -> bool:
    return any(part in SKIP_DIR_NAMES for part in path.parts)


def iter_source_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in EXTENSIONS:
            continue
        if should_skip(path):
            continue
        files.append(path)
    return sorted(files)


def main() -> int:
    base = repo_root()
    violations: list[tuple[Path, int]] = []
    checked = 0

    for rel in SCAN_ROOTS:
        for path in iter_source_files(base / rel):
            checked += 1
            lines = count_non_empty_lines(path)
            if lines > MAX_LINES:
                violations.append((path.relative_to(base), lines))

    print(f"Checked {checked} source file(s); limit={MAX_LINES} non-empty lines")
    if not violations:
        print("LOC check passed.")
        return 0

    print("LOC check FAILED — files over limit:")
    for path, lines in sorted(violations, key=lambda x: (-x[1], str(x[0]))):
        print(f"  {lines:4d}  {path.as_posix()}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
