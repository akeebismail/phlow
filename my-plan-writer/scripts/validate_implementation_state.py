#!/usr/bin/env python3
"""Validate planning completeness of implementation-state memory."""

from __future__ import annotations

import argparse
import sys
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


def is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, list):
        return len(value) == 0
    return False


# Acceptance criteria that say nothing the implementer can verify. Exact-match
# only (after strip/lower) so legitimate longer criteria are never flagged.
VAGUE_ACCEPTANCE = frozenset({
    "works", "it works", "works correctly", "works as expected",
    "works properly", "done", "complete", "as expected",
    "correct behavior", "correct", "handle it", "handled",
    "handled properly", "no errors", "no bugs", "passes", "tests pass",
})


def vague_issues(task_memory: dict[str, Any], path: Path) -> list[str]:
    """Flag tasks too vague for an implementer to execute without guessing."""
    out: list[str] = []
    title = str(task_memory.get("title", "")).strip().lower()
    goal = task_memory.get("goal")
    if isinstance(goal, str) and title and goal.strip().lower() == title:
        out.append(f"{path}: goal just restates the title; describe the specific behavior")
    acceptance = task_memory.get("acceptance")
    if isinstance(acceptance, list):
        for item in acceptance:
            if isinstance(item, str) and item.strip().lower() in VAGUE_ACCEPTANCE:
                out.append(f"{path}: acceptance criterion too vague: '{item.strip()}'")
    return out


def resolve_dep(
    dep: str,
    *,
    phase_id: str,
    phase_ids: set[str],
    task_keys: set[str],
    task_ids_by_phase: dict[str, set[str]],
) -> bool:
    if dep in phase_ids:
        return True
    if dep in task_keys:
        return True
    if "/" in dep:
        return dep in task_keys
    if dep.startswith("task-"):
        return dep in task_ids_by_phase.get(phase_id, set())
    return False


def validate_state(state_dir: Path) -> list[str]:
    errors: list[str] = []

    impl_path = state_dir / "implementation.memory.yml"
    if not impl_path.exists():
        return [f"missing implementation.memory.yml at {impl_path}"]

    impl = load_yaml(impl_path)
    phases = impl.get("phases")
    if not isinstance(phases, list) or not phases:
        return errors + ["implementation.memory.yml has no phases"]

    phase_ids: set[str] = set()
    task_keys: set[str] = set()
    task_ids_by_phase: dict[str, set[str]] = {}

    for phase_entry in phases:
        if not isinstance(phase_entry, dict):
            errors.append("implementation.memory.yml phase entry must be a mapping")
            continue
        pid = phase_entry.get("id")
        if not pid:
            errors.append("implementation.memory.yml phase entry missing id")
            continue
        phase_ids.add(pid)

        phase_dir = state_dir / "phases" / pid
        if not phase_dir.is_dir():
            errors.append(f"missing phase folder: {phase_dir}")
            continue

        phase_memory_path = phase_dir / "phase.memory.yml"
        if not phase_memory_path.exists():
            errors.append(f"missing phase memory: {phase_memory_path}")
            continue

        phase_memory = load_yaml(phase_memory_path)
        if is_empty(phase_memory.get("goal")):
            errors.append(f"{phase_memory_path}: goal is empty")
        if is_empty(phase_memory.get("acceptance")):
            errors.append(f"{phase_memory_path}: acceptance is empty")

        phase_depends = phase_memory.get("depends_on", [])
        if not isinstance(phase_depends, list):
            errors.append(f"{phase_memory_path}: depends_on must be a list")
            phase_depends = []

        tasks = phase_memory.get("tasks")
        if not isinstance(tasks, list) or not tasks:
            errors.append(f"{phase_memory_path}: no tasks listed")
            continue

        tasks_dir = phase_dir / "tasks"
        if not tasks_dir.is_dir():
            errors.append(f"missing tasks folder: {tasks_dir}")
            continue

        task_ids_by_phase[pid] = set()

        for task_entry in tasks:
            if not isinstance(task_entry, dict):
                errors.append(f"{phase_memory_path}: task entry must be a mapping")
                continue
            tid = task_entry.get("id")
            if not tid:
                errors.append(f"{phase_memory_path}: task entry missing id")
                continue

            task_ids_by_phase[pid].add(tid)
            task_keys.add(f"{pid}/{tid}")

            task_memory_path = tasks_dir / f"{tid}.memory.yml"
            if not task_memory_path.exists():
                errors.append(f"missing task memory: {task_memory_path}")
                continue

            task_memory = load_yaml(task_memory_path)
            if is_empty(task_memory.get("goal")):
                errors.append(f"{task_memory_path}: goal is empty")
            if is_empty(task_memory.get("acceptance")):
                errors.append(f"{task_memory_path}: acceptance is empty")
            if is_empty(task_memory.get("gate_profile")):
                errors.append(f"{task_memory_path}: gate_profile is missing")

            errors.extend(vague_issues(task_memory, task_memory_path))

            delegates = task_memory.get("delegates", {})
            if not isinstance(delegates, dict):
                errors.append(f"{task_memory_path}: delegates must be a mapping")
                delegates = {}
            if is_empty(delegates.get("implementation")):
                errors.append(f"{task_memory_path}: implementation delegate is missing")
            if is_empty(delegates.get("code_review")):
                errors.append(f"{task_memory_path}: code review delegate is missing")

            task_depends = task_memory.get("depends_on", [])
            if not isinstance(task_depends, list):
                errors.append(f"{task_memory_path}: depends_on must be a list")
                task_depends = []

    for phase_entry in phases:
        if not isinstance(phase_entry, dict):
            continue
        pid = phase_entry.get("id")
        if not pid:
            continue
        phase_memory_path = state_dir / "phases" / pid / "phase.memory.yml"
        if not phase_memory_path.exists():
            continue
        phase_memory = load_yaml(phase_memory_path)
        for dep in phase_memory.get("depends_on", []):
            if not isinstance(dep, str):
                errors.append(f"{phase_memory_path}: depends_on entries must be strings")
                continue
            if not resolve_dep(
                dep,
                phase_id=pid,
                phase_ids=phase_ids,
                task_keys=task_keys,
                task_ids_by_phase=task_ids_by_phase,
            ):
                errors.append(f"{phase_memory_path}: unknown dependency '{dep}'")

        phase_dir = state_dir / "phases" / pid
        tasks_dir = phase_dir / "tasks"
        for task_entry in phase_memory.get("tasks", []):
            if not isinstance(task_entry, dict):
                continue
            tid = task_entry.get("id")
            if not tid:
                continue
            task_memory_path = tasks_dir / f"{tid}.memory.yml"
            if not task_memory_path.exists():
                continue
            task_memory = load_yaml(task_memory_path)
            for dep in task_memory.get("depends_on", []):
                if not isinstance(dep, str):
                    errors.append(f"{task_memory_path}: depends_on entries must be strings")
                    continue
                if not resolve_dep(
                    dep,
                    phase_id=pid,
                    phase_ids=phase_ids,
                    task_keys=task_keys,
                    task_ids_by_phase=task_ids_by_phase,
                ):
                    errors.append(f"{task_memory_path}: unknown dependency '{dep}'")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate planning completeness of implementation-state memory"
    )
    parser.add_argument(
        "state_dir",
        type=Path,
        help="Path to implementation-state directory",
    )
    args = parser.parse_args()

    if not args.state_dir.is_dir():
        print(f"error: state directory not found: {args.state_dir}", file=sys.stderr)
        return 1

    try:
        errors = validate_state(args.state_dir)
    except ValueError as exc:
        print("validation failed:", file=sys.stderr)
        print(f"  - {exc}", file=sys.stderr)
        return 1
    if errors:
        print("validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print(f"validation passed: {args.state_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
