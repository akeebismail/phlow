#!/usr/bin/env python3
"""Emit compact execution snapshot for lower-model orchestration."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _gate_lib import (
    determine_active_work,
    format_gate_result,
    read_implementation_memory,
    skill_root,
)


def compact_state(state_dir: Path, skill: Path) -> dict:
    impl = read_implementation_memory(state_dir)
    plan = impl.get("plan", {})
    active = determine_active_work(state_dir, skill)
    next_payload = format_gate_result(state_dir, skill, active)

    return {
        "plan_id": plan.get("id"),
        "plan_status": plan.get("status"),
        "current_phase": plan.get("current_phase"),
        "current_task": plan.get("current_task"),
        "phase_count": len(impl.get("phases", [])),
        "next": next_payload,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compact implementation state snapshot")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--skill-root", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()

    try:
        payload = compact_state(state_dir, skill)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        import yaml

        print(yaml.dump(payload, default_flow_style=False, sort_keys=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
