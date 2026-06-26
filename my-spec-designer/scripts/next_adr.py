#!/usr/bin/env python3
"""Compute the next sequential ADR number/path for a docs/adr directory.

The model authors ADR *content* (judgment); this only handles the mechanical
numbering so concurrent/sequential ADRs never collide. It does NOT create the
file — print the path, then write the ADR there using ADR-FORMAT.md.

Examples:
  next_adr.py --dir docs/adr
  next_adr.py --dir docs/adr --title "Event-sourced orders"
  next_adr.py --dir src/ordering/docs/adr --title "Postgres for write model" --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Matches an ADR filename's leading sequence number: 0001-..., 12-..., etc.
ADR_NUM_RE = re.compile(r"^(\d+)[-_]")


def slugify(title: str) -> str:
    slug = title.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")


def next_number(adr_dir: Path) -> int:
    highest = 0
    if adr_dir.is_dir():
        for entry in adr_dir.iterdir():
            if not entry.is_file() or entry.suffix.lower() != ".md":
                continue
            match = ADR_NUM_RE.match(entry.name)
            if match:
                highest = max(highest, int(match.group(1)))
    return highest + 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Next ADR number/path")
    parser.add_argument("--dir", type=Path, default=Path("docs/adr"), help="ADR directory")
    parser.add_argument("--title", help="ADR title; slugified into the filename")
    parser.add_argument("--width", type=int, default=4, help="Zero-pad width (default 4)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    number = next_number(args.dir)
    num_str = str(number).zfill(args.width)
    slug = slugify(args.title) if args.title else None
    filename = f"{num_str}-{slug}.md" if slug else f"{num_str}-<slug>.md"
    path = args.dir / filename

    payload = {
        "next_number": number,
        "next_id": num_str,
        "dir": str(args.dir),
        "filename": filename,
        "path": str(path),
        "dir_exists": args.dir.is_dir(),
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(str(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
