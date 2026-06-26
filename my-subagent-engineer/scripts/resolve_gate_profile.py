#!/usr/bin/env python3
"""Resolve effective gate list from profile + overrides."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _gate_lib import (
    determine_active_work,
    format_gate_result,
    resolve_scope_gates,
    skill_root,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve effective gate profile")
    parser.add_argument("--state", type=Path, required=True, help="implementation-state dir")
    parser.add_argument(
        "--scope",
        choices=("task", "phase", "finalization", "auto"),
        default="auto",
        help="Resolution scope",
    )
    parser.add_argument("--phase", help="Phase id for task/phase scope")
    parser.add_argument("--task", help="Task id for task scope")
    parser.add_argument("--skill-root", type=Path, help="Override skill root path")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    args = parser.parse_args()

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()

    if not state_dir.is_dir():
        print(f"error: state directory not found: {state_dir}", file=sys.stderr)
        return 1

    try:
        if args.scope == "auto":
            active = determine_active_work(state_dir, skill)
            if active.get("scope") == "error":
                print("error: override validation failed:", file=sys.stderr)
                for err in active.get("errors", []):
                    print(f"  - {err}", file=sys.stderr)
                return 1
            scope = active.get("scope")
            if scope in ("done", "advance_phase"):
                payload = format_gate_result(state_dir, skill, active)
            else:
                gates = active.get("gates", [])
                payload = {
                    "ok": True,
                    "scope": scope,
                    "phase": active.get("phase"),
                    "task": active.get("task"),
                    "gates": [{"id": g["id"], "required": g.get("required", True)} for g in gates],
                    "gate_details": gates,
                }
        else:
            gates, context, memory, errors = resolve_scope_gates(
                state_dir, skill, args.scope, args.phase, args.task
            )
            if errors:
                print("error: override validation failed:", file=sys.stderr)
                for err in errors:
                    print(f"  - {err}", file=sys.stderr)
                return 1
            payload = {
                "ok": True,
                "scope": args.scope,
                "phase": args.phase,
                "task": args.task,
                "profile": context.get("profile", {}).get("id"),
                "gates": [{"id": g["id"], "required": g.get("required", True)} for g in gates],
                "gate_details": gates,
                "completed_gates": memory.get("completed_gates", []),
                "blocked_gates": memory.get("blocked_gates", []),
            }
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
