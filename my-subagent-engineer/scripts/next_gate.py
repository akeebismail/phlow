#!/usr/bin/env python3
"""Return the next required gate for the active plan execution."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _gate_lib import determine_active_work, format_gate_result, skill_root


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute next required gate")
    parser.add_argument("--state", type=Path, required=True, help="implementation-state dir")
    parser.add_argument("--skill-root", type=Path, help="Override skill root path")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    args = parser.parse_args()

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()

    if not state_dir.is_dir():
        print(f"error: state directory not found: {state_dir}", file=sys.stderr)
        return 1

    try:
        active = determine_active_work(state_dir, skill)
        payload = format_gate_result(state_dir, skill, active)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not payload.get("ok", True):
        for err in payload.get("errors", []):
            print(f"  - {err}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        import yaml

        print(yaml.dump(payload, default_flow_style=False, sort_keys=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
