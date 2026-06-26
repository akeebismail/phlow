#!/usr/bin/env python3
"""Verify a gate is complete (evidence present, memory updated)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _gate_lib import (
    evidence_path_for_gate,
    read_implementation_memory,
    read_phase_memory,
    read_task_memory,
    resolve_scope_gates,
    skill_root,
)


def gate_memory_path(
    state_dir: Path, scope: str, phase_id: str | None, task_id: str | None
) -> Path:
    if scope == "task":
        assert phase_id and task_id
        return state_dir / "phases" / phase_id / "tasks" / f"{task_id}.memory.yml"
    if scope == "phase":
        assert phase_id
        return state_dir / "phases" / phase_id / "phase.memory.yml"
    return state_dir / "implementation.memory.yml"


def load_scope_memory(
    state_dir: Path, scope: str, phase_id: str | None, task_id: str | None
) -> dict:
    if scope == "task":
        return read_task_memory(state_dir, phase_id, task_id)  # type: ignore[arg-type]
    if scope == "phase":
        phase = read_phase_memory(state_dir, phase_id)  # type: ignore[arg-type]
        return phase.get("phase_gates", {})
    impl = read_implementation_memory(state_dir)
    return impl.get("finalization", {})


def check_gate_complete(
    state_dir: Path,
    skill: Path,
    *,
    scope: str,
    phase_id: str | None,
    task_id: str | None,
    gate_id: str,
    require_evidence: bool,
) -> dict:
    gates, _, memory, errors = resolve_scope_gates(state_dir, skill, scope, phase_id, task_id)
    if errors:
        return {"ok": False, "errors": errors}

    gate = next((g for g in gates if g["id"] == gate_id), None)
    if gate is None:
        return {"ok": False, "errors": [f"gate '{gate_id}' not in effective profile for {scope}"]}

    completed = set(memory.get("completed_gates", []))
    evidence_map = memory.get("evidence", {})
    if not isinstance(evidence_map, dict):
        evidence_map = {}

    evidence_file = evidence_path_for_gate(
        state_dir,
        scope=scope,
        phase_id=phase_id,
        task_id=task_id,
        gate=gate,
    )
    evidence_ok = evidence_file.exists() or gate_id in evidence_map
    memory_ok = gate_id in completed

    ok = memory_ok and (evidence_ok or not require_evidence)
    return {
        "ok": ok,
        "gate": gate_id,
        "scope": scope,
        "phase": phase_id,
        "task": task_id,
        "memory_recorded": memory_ok,
        "evidence_present": evidence_ok,
        "expected_evidence": str(evidence_file),
        "errors": [] if ok else ["gate incomplete: memory and/or evidence missing"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check gate completion")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--scope", choices=("task", "phase", "finalization"), required=True)
    parser.add_argument("--phase")
    parser.add_argument("--task")
    parser.add_argument("--gate", required=True, help="Gate id to verify")
    parser.add_argument("--skill-root", type=Path)
    parser.add_argument(
        "--no-evidence",
        action="store_true",
        help="Do not require evidence file (memory only)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()

    try:
        result = check_gate_complete(
            state_dir,
            skill,
            scope=args.scope,
            phase_id=args.phase,
            task_id=args.task,
            gate_id=args.gate,
            require_evidence=not args.no_evidence,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        import yaml

        print(yaml.dump(result, default_flow_style=False, sort_keys=False))

    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
