#!/usr/bin/env python3
"""Initialize engineer fields in implementation.memory.yml at run start."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _gate_lib import _git, dump_yaml, load_yaml, read_implementation_memory, skill_root


def rel_path(from_dir: Path, target: Path) -> str:
    try:
        return str(target.resolve().relative_to(from_dir.resolve()))
    except ValueError:
        return str(target.resolve())


def scaffold_plan_state(state_dir: Path, skill: Path, *, force: bool) -> dict:
    impl_path = state_dir / "implementation.memory.yml"
    impl = read_implementation_memory(state_dir)
    state_resolved = state_dir.resolve()
    skill_resolved = skill.resolve()

    implementation_block = impl.get("implementation")
    if isinstance(implementation_block, dict) and implementation_block.get("skill_root") and not force:
        return {"ok": True, "updated": False, "message": "implementation block already present"}

    defaults = impl.get("defaults", {})
    if not isinstance(defaults, dict):
        defaults = {}

    prior = impl.get("implementation") if isinstance(impl.get("implementation"), dict) else {}
    # base_sha = HEAD at prep (the branch fork point) — the anchor for the git
    # reality check. Preserve it across re-scaffolds so the diff range stays stable.
    base_sha = prior.get("base_sha") or _git(["rev-parse", "HEAD"], state_dir)

    impl["implementation"] = {
        "skill": "my-subagent-engineer",
        "skill_root": rel_path(state_resolved.parent, skill_resolved),
        "gate_profile_root": rel_path(
            state_resolved.parent, skill_resolved / "gate-profiles"
        ),
        "default_gate_profile": defaults.get("gate_profile", "standard-implementation"),
        "default_gate_profile_version": defaults.get("gate_profile_version", 1),
        "base_sha": base_sha,
        "gate_overrides": prior.get("gate_overrides", {}),
    }

    plan = impl.setdefault("plan", {})
    if plan.get("status") == "approved":
        plan["status"] = "in_progress"

    report_path = state_dir / "implementation.report.md"
    if not report_path.exists() or force:
        report_path.write_text(
            "# Implementation Report\n\nUpdated during my-subagent-engineer execution.\n",
            encoding="utf-8",
        )

    dump_yaml(impl_path, impl)
    return {
        "ok": True,
        "updated": True,
        "implementation_path": str(impl_path),
        "report_path": str(report_path),
        "skill_root": impl["implementation"]["skill_root"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Initialize implementation engineer block in plan state"
    )
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--skill-root", type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--validate-plan", action="store_true", help="Run check_plan.py after")
    args = parser.parse_args()

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()

    if not state_dir.is_dir():
        print(f"error: state directory not found: {state_dir}", file=sys.stderr)
        return 1

    try:
        result = scaffold_plan_state(state_dir, skill, force=args.force)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    import yaml

    print(yaml.dump(result, default_flow_style=False, sort_keys=False))

    if args.validate_plan:
        check_plan = Path(__file__).parent / "check_plan.py"
        proc = subprocess.run(
            [sys.executable, str(check_plan), "--state", str(state_dir)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print(proc.stdout)
            print(proc.stderr, file=sys.stderr)
            return proc.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
