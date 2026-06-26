#!/usr/bin/env python3
"""Scaffold implementation-state memory from implementation-outline.yml."""

from __future__ import annotations

import argparse
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print("error: PyYAML required (pip install pyyaml)", file=sys.stderr)
    sys.exit(1)


def load_yaml(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise ValueError(f"{path}: invalid YAML ({exc})") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping at the top level")
    return data


def dump_yaml(path: Path, data: dict[str, Any], *, force: bool) -> None:
    if path.exists() and not force:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.dump(
            data,
            handle,
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
        )


def write_text(path: Path, content: str, *, force: bool) -> None:
    if path.exists() and not force:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def phase_id(index: int) -> str:
    return f"phase-{index:02d}"


def task_id(index: int) -> str:
    return f"task-{index:02d}"


def build_implementation_memory(outline: dict[str, Any], phases_meta: list[dict[str, Any]]) -> dict[str, Any]:
    plan = deepcopy(outline.get("plan", {}))
    memory: dict[str, Any] = {
        "version": outline.get("version", 1),
        "plan": {
            "id": plan.get("id"),
            "title": plan.get("title"),
            "status": "planning",
            "plan_path": plan.get("plan_path"),
            "spec_path": plan.get("spec_path"),
            "current_phase": phases_meta[0]["id"] if phases_meta else None,
            "current_task": phases_meta[0]["tasks"][0]["id"] if phases_meta and phases_meta[0]["tasks"] else None,
        },
        "worktree": deepcopy(outline.get("worktree", {})),
        "model_policy": deepcopy(outline.get("model_policy", {})),
        "defaults": deepcopy(outline.get("defaults", {})),
        "phases": [
            {
                "id": phase["id"],
                "title": phase["title"],
                "status": "pending",
                "memory": f"phases/{phase['id']}/phase.memory.yml",
            }
            for phase in phases_meta
        ],
        "finalization": {
            "status": "pending",
            "completed_gates": [],
            "blocked_gates": [],
            "evidence": {},
        },
    }
    return memory


def build_phase_memory(
    phase_key: str,
    title: str,
    tasks_meta: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "id": phase_key,
        "title": title,
        "status": "pending",
        "goal": None,
        "acceptance": [],
        "depends_on": [],
        "current_task": tasks_meta[0]["id"] if tasks_meta else None,
        "tasks": [
            {
                "id": task["id"],
                "title": task["title"],
                "status": "pending",
                "memory": f"tasks/{task['id']}.memory.yml",
            }
            for task in tasks_meta
        ],
        "phase_gates": {
            "gate_profile": "standard-phase",
            "gate_profile_version": 1,
            "completed_gates": [],
            "blocked_gates": [],
            "evidence": {},
        },
        "issues": {
            "blockers": [],
            "generated_subtasks": [],
        },
    }


def build_task_memory(
    task_key: str,
    phase_key: str,
    title: str,
    outline: dict[str, Any],
) -> dict[str, Any]:
    defaults = outline.get("defaults", {})
    model_policy = outline.get("model_policy", {})
    return {
        "id": task_key,
        "phase": phase_key,
        "title": title,
        "status": "pending",
        "goal": None,
        "acceptance": [],
        "depends_on": [],
        "domain": None,
        "domain_skill": None,
        "delegates": {
            "implementation": defaults.get(
                "implementation_delegate", "superpowers:subagent-driven-development"
            ),
            "code_review": defaults.get(
                "code_review_delegate", "superpowers:requesting-code-review"
            ),
            "mcp_review": "mcp-review",
        },
        "mcp_review_required": defaults.get("mcp_review_required", True),
        "model_policy": {
            "high_model_required": model_policy.get("high_model_required", False),
            "preferred_model": model_policy.get("default_model", "composer-2.5"),
            "degraded_mode_allowed": model_policy.get("degraded_mode_allowed", True),
        },
        "gate_profile": defaults.get("gate_profile", "standard-implementation"),
        "gate_profile_version": defaults.get("gate_profile_version", 1),
        "gate_overrides": {
            "add": [],
            "add_after": {},
            "skip": [],
        },
        "current_gate": "enrich_task",
        "completed_gates": [],
        "blocked_gates": [],
        "evidence": {},
        "risks": [],
        "test_expectations": [],
        "issues": {
            "review_findings": [],
            "mcp_findings": [],
            "test_failures": [],
            "generated_subtasks": [],
        },
    }


def scaffold(outline_path: Path, out_dir: Path, *, force: bool) -> None:
    outline = load_yaml(outline_path)
    phases = outline.get("phases")
    if not isinstance(phases, list) or not phases:
        raise ValueError("implementation-outline.yml must include at least one phase")

    phases_meta: list[dict[str, Any]] = []
    for phase_index, phase in enumerate(phases, start=1):
        if not isinstance(phase, dict):
            raise ValueError(f"phase {phase_index} must be a mapping")
        title = phase.get("title")
        if not title:
            raise ValueError(f"phase {phase_index} is missing title")

        tasks = phase.get("tasks")
        if not isinstance(tasks, list) or not tasks:
            raise ValueError(f"phase {phase_index} must include at least one task")

        phase_key = phase_id(phase_index)
        tasks_meta: list[dict[str, Any]] = []
        for task_index, task in enumerate(tasks, start=1):
            if not isinstance(task, dict):
                raise ValueError(f"phase {phase_index} task {task_index} must be a mapping")
            task_title = task.get("title")
            if not task_title:
                raise ValueError(f"phase {phase_index} task {task_index} is missing title")
            tasks_meta.append({"id": task_id(task_index), "title": task_title})

        phases_meta.append({"id": phase_key, "title": title, "tasks": tasks_meta})

        phase_dir = out_dir / "phases" / phase_key
        dump_yaml(
            phase_dir / "phase.memory.yml",
            build_phase_memory(phase_key, title, tasks_meta),
            force=force,
        )
        write_text(
            phase_dir / "report.md",
            f"# {title}\n\nPhase report placeholder. Updated during implementation.\n",
            force=force,
        )

        tasks_dir = phase_dir / "tasks"
        for task in tasks_meta:
            dump_yaml(
                tasks_dir / f"{task['id']}.memory.yml",
                build_task_memory(task["id"], phase_key, task["title"], outline),
                force=force,
            )

    dump_yaml(
        out_dir / "implementation.memory.yml",
        build_implementation_memory(outline, phases_meta),
        force=force,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold implementation-state memory from implementation-outline.yml"
    )
    parser.add_argument("outline", type=Path, help="Path to implementation-outline.yml")
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output directory for implementation-state",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing scaffold files",
    )
    args = parser.parse_args()

    if not args.outline.exists():
        print(f"error: outline not found: {args.outline}", file=sys.stderr)
        return 1

    try:
        scaffold(args.outline, args.out, force=args.force)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"scaffolded implementation-state at {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
