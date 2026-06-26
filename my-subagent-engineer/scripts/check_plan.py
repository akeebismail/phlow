#!/usr/bin/env python3
"""Verify plan is approved and ready for my-subagent-engineer."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from _gate_lib import implementation_config, phase_ids, read_implementation_memory, skill_root


APPROVED_STATUSES = {"approved", "in_progress", "implementing"}


def check_worktree(state_dir: Path, impl: dict, errors: list[str], warnings: list[str]) -> dict:
    """Enforce that we run on the branch my-spec-designer created, when recorded.

    Returns {expected_branch, current_branch}. Tolerant: if no worktree contract
    is recorded, or git is unavailable, it warns rather than blocking.
    """
    wt = impl.get("worktree", {})
    info: dict = {"expected_branch": None, "current_branch": None}
    if not isinstance(wt, dict) or not wt.get("branch_name"):
        return info  # no worktree contract → nothing to enforce
    expected = str(wt["branch_name"])
    info["expected_branch"] = expected
    try:
        proc = subprocess.run(
            ["git", "-C", str(state_dir), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        warnings.append("git not available; cannot verify worktree branch")
        return info
    if proc.returncode != 0:
        warnings.append(f"not a git working tree at {state_dir}; cannot verify worktree branch")
        return info
    actual = proc.stdout.strip()
    info["current_branch"] = actual
    if actual != expected:
        errors.append(
            f"worktree branch mismatch: on '{actual}', expected '{expected}' "
            "(run inside the worktree created by my-spec-designer)"
        )
    return info


def check_plan(state_dir: Path, skill: Path) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    impl_path = state_dir / "implementation.memory.yml"
    if not impl_path.exists():
        return {"ok": False, "errors": [f"missing {impl_path}"], "warnings": warnings}

    impl = read_implementation_memory(state_dir)
    plan = impl.get("plan", {})
    status = plan.get("status")
    if status not in APPROVED_STATUSES:
        errors.append(
            f"plan.status is '{status}'; expected one of {sorted(APPROVED_STATUSES)} "
            "(handoff requires approved plan from my-plan-writer)"
        )

    config = implementation_config(impl, skill)
    skill_root_path = Path(config["skill_root"])
    if not skill_root_path.is_dir():
        errors.append(f"skill_root not found: {skill_root_path}")

    profile_root = Path(config["gate_profile_root"])
    if not profile_root.is_dir():
        warnings.append(f"gate_profile_root not found: {profile_root}")

    phases = phase_ids(impl)
    if not phases:
        errors.append("no phases in implementation.memory.yml")

    for phase_id in phases:
        phase_dir = state_dir / "phases" / phase_id
        if not phase_dir.is_dir():
            errors.append(f"missing phase directory: {phase_dir}")

    impl_block = impl.get("implementation")
    if not isinstance(impl_block, dict) or not impl_block.get("skill_root"):
        warnings.append(
            "implementation block missing in memory; run scaffold_plan_state.py to initialize"
        )

    wt_info = check_worktree(state_dir, impl, errors, warnings)

    return {
        "ok": not errors,
        "plan_status": status,
        "phase_count": len(phases),
        "skill_root": str(skill_root_path),
        "default_gate_profile": config["default_gate_profile"],
        "expected_branch": wt_info["expected_branch"],
        "current_branch": wt_info["current_branch"],
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check plan readiness for implementation")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--skill-root", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()

    if not state_dir.is_dir():
        print(f"error: state directory not found: {state_dir}", file=sys.stderr)
        return 1

    result = check_plan(state_dir, skill)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        import yaml

        print(yaml.dump(result, default_flow_style=False, sort_keys=False))

    if result.get("warnings"):
        for warning in result["warnings"]:
            print(f"warning: {warning}", file=sys.stderr)

    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
