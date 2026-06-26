#!/usr/bin/env python3
"""Mark a gate complete and advance current_gate pointer."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from _gate_lib import (
    MAX_GATE_ATTEMPTS,
    dump_yaml,
    evidence_path_for_gate,
    gate_attempt_count,
    read_implementation_memory,
    read_phase_memory,
    read_task_memory,
    resolve_scope_gates,
    skill_root,
    sync_plan_pointer,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def record_failed_attempt(
    state_dir: Path,
    skill: Path,
    scope: str,
    phase_id: str | None,
    task_id: str | None,
    memory: dict,
    gate_id: str,
    note: str | None,
) -> tuple[int, bool, Path | None]:
    """Count a failed gate attempt. At the cap, auto-block + write a report.

    Below the cap the gate stays incomplete (not blocked), so next_gate.py
    returns it again for retry. At MAX_GATE_ATTEMPTS it is added to
    blocked_gates and a `.blocked.md` report is written; next_gate.py then
    skips it and the flow continues — it never halts.
    """
    attempts = memory.get("gate_attempts", {})
    if not isinstance(attempts, dict):
        attempts = {}
    n = gate_attempt_count(memory, gate_id) + 1
    attempts[gate_id] = n
    memory["gate_attempts"] = attempts
    memory["last_updated"] = utc_now()

    if n < MAX_GATE_ATTEMPTS:
        return n, False, None

    blocked = list(memory.get("blocked_gates", []))
    if gate_id not in blocked:
        blocked.append(gate_id)
    memory["blocked_gates"] = blocked

    gates, _, _, errors = resolve_scope_gates(state_dir, skill, scope, phase_id, task_id)
    if errors:
        raise ValueError("; ".join(errors))
    gate = next((g for g in gates if g["id"] == gate_id), {"id": gate_id})
    evidence = evidence_path_for_gate(
        state_dir, scope=scope, phase_id=phase_id, task_id=task_id, gate=gate
    )
    report_path = evidence.with_name(evidence.stem + ".blocked.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        f"# BLOCKED: {gate_id}\n\n"
        f"Gate failed {n} attempts (max {MAX_GATE_ATTEMPTS}). Recorded as blocked; "
        f"the flow continues to the next gate.\n\n"
        f"## Last failure note\n\n{note or '(none provided)'}\n\n"
        f"## Follow-up\n\n"
        f"- Resolve the issue and re-run this gate to unblock, or address it in a "
        f"review-fix pass.\n"
        f"- This block is surfaced in the finalization report.\n",
        encoding="utf-8",
    )
    reports = memory.get("blocked_reports", {})
    if not isinstance(reports, dict):
        reports = {}
    reports[gate_id] = str(report_path)
    memory["blocked_reports"] = reports
    return n, True, report_path


def update_memory_gate(
    memory: dict,
    gate_id: str,
    evidence_path: Path | None,
    *,
    block: bool,
) -> None:
    completed = list(memory.get("completed_gates", []))
    blocked = list(memory.get("blocked_gates", []))
    evidence = memory.get("evidence", {})
    if not isinstance(evidence, dict):
        evidence = {}

    if block:
        if gate_id not in blocked:
            blocked.append(gate_id)
        memory["blocked_gates"] = blocked
        if memory.get("status") not in ("blocked", "complete"):
            memory["status"] = "blocked"
        return

    if gate_id not in completed:
        completed.append(gate_id)
    memory["completed_gates"] = completed
    memory["current_gate"] = gate_id
    if evidence_path:
        evidence[gate_id] = str(evidence_path)
    memory["evidence"] = evidence
    memory["last_updated"] = utc_now()


def advance_current_gate(
    state_dir: Path,
    skill: Path,
    scope: str,
    phase_id: str | None,
    task_id: str | None,
    completed_gate: str,
) -> str | None:
    gates, _, memory, errors = resolve_scope_gates(state_dir, skill, scope, phase_id, task_id)
    if errors:
        raise ValueError("; ".join(errors))
    completed = set(memory.get("completed_gates", []))
    completed.add(completed_gate)
    for gate in gates:
        if gate.get("required", True) and gate["id"] not in completed:
            return gate["id"]
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Update gate completion in memory")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--scope", choices=("task", "phase", "finalization"), required=True)
    parser.add_argument("--phase")
    parser.add_argument("--task")
    parser.add_argument("--gate", required=True, help="Gate id being completed")
    parser.add_argument("--evidence", type=Path, help="Evidence file path")
    parser.add_argument("--complete", action="store_true", help="Mark gate complete")
    parser.add_argument("--block", action="store_true", help="Mark gate blocked immediately")
    parser.add_argument(
        "--fail",
        action="store_true",
        help="Record a failed attempt; retries until max attempts, then auto-blocks with a report",
    )
    parser.add_argument("--note", help="Failure note recorded in the blocked report")
    parser.add_argument("--skill-root", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if not args.complete and not args.block and not args.fail:
        print("error: specify --complete, --fail, or --block", file=sys.stderr)
        return 1

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()

    try:
        if args.scope == "task":
            if not args.phase or not args.task:
                raise ValueError("--phase and --task required for task scope")
            memory_path = state_dir / "phases" / args.phase / "tasks" / f"{args.task}.memory.yml"
            memory = read_task_memory(state_dir, args.phase, args.task)
            root_doc = memory
        elif args.scope == "phase":
            if not args.phase:
                raise ValueError("--phase required for phase scope")
            memory_path = state_dir / "phases" / args.phase / "phase.memory.yml"
            root_doc = read_phase_memory(state_dir, args.phase)
            memory = root_doc.setdefault("phase_gates", {})
        else:
            memory_path = state_dir / "implementation.memory.yml"
            root_doc = read_implementation_memory(state_dir)
            memory = root_doc.setdefault("finalization", {})

        if args.fail:
            attempts, capped, report_path = record_failed_attempt(
                state_dir, skill, args.scope, args.phase, args.task, memory, args.gate, args.note
            )
            dump_yaml(memory_path, root_doc)
            payload = {
                "ok": True,
                "scope": args.scope,
                "phase": args.phase,
                "task": args.task,
                "gate": args.gate,
                "action": "fail",
                "attempts": attempts,
                "attempts_remaining": max(0, MAX_GATE_ATTEMPTS - attempts),
                "blocked": capped,
                "blocked_report": str(report_path) if report_path else None,
                "next_action": "advance" if capped else "retry_same_gate",
                "blocked_gates": memory.get("blocked_gates", []),
            }
        else:
            update_memory_gate(memory, args.gate, args.evidence, block=args.block)

            if not args.block:
                next_gate = advance_current_gate(
                    state_dir, skill, args.scope, args.phase, args.task, args.gate
                )
                if next_gate:
                    memory["current_gate"] = next_gate
                elif args.scope == "task":
                    memory["status"] = "complete"
                elif args.scope == "phase":
                    root_doc["status"] = "complete"
                else:
                    memory["status"] = "complete"
                    root_doc.setdefault("plan", {})["status"] = "complete"

            dump_yaml(memory_path, root_doc)

            payload = {
                "ok": True,
                "scope": args.scope,
                "phase": args.phase,
                "task": args.task,
                "gate": args.gate,
                "blocked": args.block,
                "current_gate": memory.get("current_gate"),
                "completed_gates": memory.get("completed_gates", []),
            }

        # Keep plan.current_phase / current_task pointed at the next active gate
        # so compact_state.py and progress reports stay accurate. Best-effort:
        # a sync failure never undoes the gate update above.
        try:
            pointer = sync_plan_pointer(state_dir, skill)
        except (FileNotFoundError, ValueError):
            pointer = {"updated": False}
        payload["current_phase"] = pointer.get("current_phase")
        payload["current_task"] = pointer.get("current_task")
        payload["pointer_synced"] = pointer.get("updated", False)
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
