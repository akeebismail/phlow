"""Shared gate profile resolution for my-subagent-engineer."""

from __future__ import annotations

import re
import subprocess
from copy import deepcopy
from pathlib import Path
from typing import Any


def _git(args: list[str], cwd: Path) -> str | None:
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    except (FileNotFoundError, OSError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def branch_source_changes(state_dir: Path, base_sha: str | None = None) -> tuple[bool, str, list[str]]:
    """Did real source change on this branch (not just evidence files)?

    Looks at both committed (base..HEAD) and uncommitted (working tree) changes,
    and excludes anything under `implementation-state/`. Anchors "done" to git
    reality so a review/fix that only edits `evidence/*.md` is caught.

    Returns (ok, detail, source_files). Best-effort: if git/base can't be
    resolved, returns ok=True ("skipped") — it never false-blocks.
    """
    top = _git(["rev-parse", "--show-toplevel"], state_dir)
    if top is None:
        return True, "git unavailable", []
    repo = Path(top)  # run all git ops from the repo root so paths are root-relative

    base = base_sha
    if not base:
        up = _git(["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"], repo)
        for ref in ([up] if up else []) + ["origin/main", "origin/master", "main", "master"]:
            if ref:
                mb = _git(["merge-base", "HEAD", ref], repo)
                if mb:
                    base = mb
                    break

    files: set[str] = set()
    if base:
        committed = _git(["diff", "--name-only", f"{base}..HEAD"], repo)
        if committed:
            files.update(l for l in committed.splitlines() if l.strip())
    # -uall lists individual untracked files (not collapsed dirs).
    worktree = _git(["status", "--porcelain", "--untracked-files=all"], repo)
    if worktree is not None:
        for line in worktree.splitlines():
            path = line[3:].strip()
            if " -> " in path:
                path = path.split(" -> ")[-1]
            path = path.strip().strip('"')
            if path:
                files.add(path)
    elif not base:
        return True, "git state undeterminable", []

    if not files:
        return False, "branch has no changes vs base — nothing was implemented", []
    # Bookkeeping, not source: implementation-state (memory/evidence) and the
    # spec/plan docs tree. Real source is everything else.
    bookkeeping = ("implementation-state/", "docs/superpowers/")
    source = sorted(f for f in files if not any(b in f for b in bookkeeping))
    if not source:
        return False, "branch diff touched ONLY plan/evidence bookkeeping — no real source code changed", []
    return True, f"{len(source)} source file(s) changed", source

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore


GATE_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")

# A required gate that keeps failing is retried up to this many attempts, then
# auto-blocked with a report so the flow continues to the next gate (never halts).
MAX_GATE_ATTEMPTS = 4


def gate_attempt_count(memory: dict[str, Any], gate_id: str) -> int:
    attempts = memory.get("gate_attempts", {})
    if not isinstance(attempts, dict):
        return 0
    try:
        return int(attempts.get(gate_id, 0))
    except (TypeError, ValueError):
        return 0


def require_yaml() -> None:
    if yaml is None:
        raise RuntimeError("PyYAML required (pip install pyyaml)")


def load_yaml(path: Path) -> dict[str, Any]:
    require_yaml()
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping at the top level")
    return data


def dump_yaml(path: Path, data: dict[str, Any]) -> None:
    require_yaml()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.dump(
            data,
            handle,
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
        )


def skill_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    return Path(__file__).resolve().parent.parent


def gate_id_to_instruction_filename(gate_id: str) -> str:
    return gate_id.replace("_", "-") + ".md"


def default_instruction_for_gate(gate_id: str) -> str:
    return f"gate-instructions/{gate_id_to_instruction_filename(gate_id)}"


def normalize_gate_entry(entry: Any, skill: Path) -> dict[str, Any]:
    if isinstance(entry, str):
        gate_id = entry
        return {
            "id": gate_id,
            "required": True,
            "instruction": default_instruction_for_gate(gate_id),
        }
    if not isinstance(entry, dict):
        raise ValueError(f"invalid gate entry: {entry!r}")
    gate_id = entry.get("id")
    if not gate_id or not isinstance(gate_id, str):
        raise ValueError(f"gate entry missing string id: {entry!r}")
    if not GATE_ID_RE.match(gate_id):
        raise ValueError(f"invalid gate id '{gate_id}'")
    normalized = deepcopy(entry)
    instruction = normalized.get("instruction")
    if not instruction:
        normalized["instruction"] = default_instruction_for_gate(gate_id)
    normalized.setdefault("required", True)
    return normalized


def profile_path(skill: Path, profile_id: str, version: int | None) -> Path:
    root = skill / "gate-profiles"
    if version is not None:
        pinned = root / f"{profile_id}.v{version}.yml"
        if pinned.exists():
            return pinned
    unpinned = root / f"{profile_id}.yml"
    if unpinned.exists():
        return unpinned
    if version is not None:
        raise FileNotFoundError(f"gate profile not found: {profile_id} v{version}")
    raise FileNotFoundError(f"gate profile not found: {profile_id}")


def load_profile(skill: Path, profile_id: str, version: int | None = None) -> dict[str, Any]:
    path = profile_path(skill, profile_id, version)
    profile = load_yaml(path)
    if profile.get("id") and profile["id"] != profile_id:
        raise ValueError(f"{path}: id mismatch ({profile['id']} != {profile_id})")
    gates_raw = profile.get("gates")
    if not isinstance(gates_raw, list) or not gates_raw:
        raise ValueError(f"{path}: gates must be a non-empty list")
    gates = [normalize_gate_entry(g, skill) for g in gates_raw]
    return {
        "id": profile_id,
        "version": profile.get("version", version),
        "description": profile.get("description"),
        "path": str(path),
        "gates": gates,
    }


def merge_skip_reasons(base: dict[str, Any], extra: dict[str, Any] | None) -> dict[str, str]:
    reasons: dict[str, str] = {}
    for key in ("reason", "skip_reasons"):
        block = base.get(key)
        if isinstance(block, dict):
            reasons.update({k: str(v) for k, v in block.items()})
    if extra:
        for key in ("reason", "skip_reasons"):
            block = extra.get(key)
            if isinstance(block, dict):
                reasons.update({k: str(v) for k, v in block.items()})
    return reasons


def collect_skip_ids(overrides: dict[str, Any] | None) -> set[str]:
    if not overrides:
        return set()
    skip = overrides.get("skip", [])
    if not isinstance(skip, list):
        return set()
    return {s for s in skip if isinstance(s, str)}


def collect_require_overrides(overrides: dict[str, Any] | None) -> dict[str, bool]:
    if not overrides:
        return {}
    require = overrides.get("require", {})
    if not isinstance(require, dict):
        return {}
    return {k: bool(v) for k, v in require.items()}


def validate_skip_reasons(skip_ids: set[str], reasons: dict[str, str]) -> list[str]:
    errors: list[str] = []
    for gate_id in sorted(skip_ids):
        if not reasons.get(gate_id, "").strip():
            errors.append(
                f"gate_overrides.skip includes '{gate_id}' but no reason provided "
                f"(gate_overrides.reason.{gate_id})"
            )
    return errors


def insert_gates_after(
    gates: list[dict[str, Any]],
    anchor_id: str,
    additions: list[Any],
    skill: Path,
) -> list[dict[str, Any]]:
    if not additions:
        return gates
    normalized_additions = [normalize_gate_entry(a, skill) for a in additions]
    result: list[dict[str, Any]] = []
    inserted = False
    for gate in gates:
        result.append(gate)
        if gate["id"] == anchor_id:
            result.extend(normalized_additions)
            inserted = True
    if not inserted:
        raise ValueError(f"add_after anchor gate not found: {anchor_id}")
    return result


def apply_overrides(
    gates: list[dict[str, Any]],
    overrides: dict[str, Any] | None,
    skill: Path,
) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    if not overrides:
        return gates, errors

    skip_ids = collect_skip_ids(overrides)
    reasons = merge_skip_reasons(overrides, None)
    errors.extend(validate_skip_reasons(skip_ids, reasons))

    require_map = collect_require_overrides(overrides)
    for gate_id, required in require_map.items():
        if not required:
            skip_ids.add(gate_id)

    result = [g for g in gates if g["id"] not in skip_ids]

    add_after = overrides.get("add_after", {})
    if isinstance(add_after, dict):
        for anchor, additions in add_after.items():
            if additions:
                result = insert_gates_after(result, anchor, additions, skill)

    add_list = overrides.get("add", [])
    if isinstance(add_list, list) and add_list:
        for entry in add_list:
            normalized = normalize_gate_entry(entry, skill)
            if not any(g["id"] == normalized["id"] for g in result):
                result.append(normalized)

    return result, errors


def resolve_instruction_path(skill: Path, instruction: str) -> Path:
    path = Path(instruction)
    if path.is_absolute():
        return path
    return (skill / instruction).resolve()


def instruction_to_evidence_name(instruction: str) -> str:
    stem = Path(instruction).stem
    return stem + ".md"


def evidence_path_for_gate(
    state_dir: Path,
    *,
    scope: str,
    phase_id: str | None,
    task_id: str | None,
    gate: dict[str, Any],
) -> Path:
    name = instruction_to_evidence_name(gate.get("instruction", gate["id"]))
    if scope == "task":
        assert phase_id and task_id
        return state_dir / "evidence" / phase_id / task_id / name
    if scope == "phase":
        assert phase_id
        return state_dir / "evidence" / phase_id / name
    return state_dir / "evidence" / "finalization" / name


def resolve_effective_gates(
    skill: Path,
    profile_id: str,
    version: int | None,
    overrides: dict[str, Any] | None,
    project_overrides: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    profile = load_profile(skill, profile_id, version)
    gates = deepcopy(profile["gates"])
    errors: list[str] = []

    if project_overrides:
        gates, project_errors = apply_overrides(gates, project_overrides, skill)
        errors.extend(project_errors)

    if overrides:
        gates, local_errors = apply_overrides(gates, overrides, skill)
        errors.extend(local_errors)

    return gates, errors, profile


def read_implementation_memory(state_dir: Path) -> dict[str, Any]:
    path = state_dir / "implementation.memory.yml"
    if not path.exists():
        raise FileNotFoundError(f"missing {path}")
    return load_yaml(path)


def sync_plan_pointer(state_dir: Path, skill: Path) -> dict[str, Any]:
    """Point plan.current_phase / plan.current_task at the next active gate.

    Advisory only — determine_active_work() does not depend on the pointer — but
    keeps compact_state.py and progress reports accurate. Call after a gate update.
    """
    impl = read_implementation_memory(state_dir)
    active = determine_active_work(state_dir, skill)
    scope = active.get("scope")
    plan = impl.setdefault("plan", {})

    if scope in ("task", "phase"):
        plan["current_phase"] = active.get("phase")
        plan["current_task"] = active.get("task")
    elif scope in ("finalization", "done"):
        plan["current_phase"] = None
        plan["current_task"] = None
    else:  # error / unknown: leave pointer unchanged
        return {"scope": scope, "updated": False}

    dump_yaml(state_dir / "implementation.memory.yml", impl)
    return {
        "scope": scope,
        "current_phase": plan.get("current_phase"),
        "current_task": plan.get("current_task"),
        "updated": True,
    }


def read_phase_memory(state_dir: Path, phase_id: str) -> dict[str, Any]:
    path = state_dir / "phases" / phase_id / "phase.memory.yml"
    if not path.exists():
        raise FileNotFoundError(f"missing {path}")
    return load_yaml(path)


def read_task_memory(state_dir: Path, phase_id: str, task_id: str) -> dict[str, Any]:
    path = state_dir / "phases" / phase_id / "tasks" / f"{task_id}.memory.yml"
    if not path.exists():
        raise FileNotFoundError(f"missing {path}")
    return load_yaml(path)


def implementation_config(impl: dict[str, Any], skill: Path) -> dict[str, Any]:
    block = impl.get("implementation", {})
    defaults = impl.get("defaults", {})
    if not isinstance(block, dict):
        block = {}
    skill_root_path = block.get("skill_root")
    resolved_skill = Path(skill_root_path).resolve() if skill_root_path else skill
    return {
        "skill": block.get("skill", "my-subagent-engineer"),
        "skill_root": resolved_skill,
        "gate_profile_root": block.get(
            "gate_profile_root", str(resolved_skill / "gate-profiles")
        ),
        "default_gate_profile": block.get(
            "default_gate_profile", defaults.get("gate_profile", "standard-implementation")
        ),
        "default_gate_profile_version": block.get(
            "gate_profile_version", defaults.get("gate_profile_version", 1)
        ),
        "gate_overrides": block.get("gate_overrides", {}),
    }


def phase_task_ids(phase_memory: dict[str, Any]) -> list[str]:
    tasks = phase_memory.get("tasks", [])
    ids: list[str] = []
    if not isinstance(tasks, list):
        return ids
    for task in tasks:
        if isinstance(task, dict) and task.get("id"):
            ids.append(task["id"])
        elif isinstance(task, str):
            ids.append(task)
    return ids


def phase_ids(impl: dict[str, Any]) -> list[str]:
    phases = impl.get("phases", [])
    ids: list[str] = []
    if not isinstance(phases, list):
        return ids
    for phase in phases:
        if isinstance(phase, dict) and phase.get("id"):
            ids.append(phase["id"])
    return ids


def task_is_complete(task_memory: dict[str, Any], effective_gates: list[dict[str, Any]]) -> bool:
    completed = set(task_memory.get("completed_gates", []))
    required_ids = {g["id"] for g in effective_gates if g.get("required", True)}
    return required_ids.issubset(completed)


def phase_is_complete(phase_memory: dict[str, Any], effective_gates: list[dict[str, Any]]) -> bool:
    phase_gates = phase_memory.get("phase_gates", {})
    completed = set(phase_gates.get("completed_gates", []))
    required_ids = {g["id"] for g in effective_gates if g.get("required", True)}
    return required_ids.issubset(completed)


def all_phase_tasks_complete(
    state_dir: Path,
    skill: Path,
    phase_id: str,
    phase_memory: dict[str, Any],
    impl: dict[str, Any],
) -> bool:
    config = implementation_config(impl, skill)
    for task_id in phase_task_ids(phase_memory):
        task_memory = read_task_memory(state_dir, phase_id, task_id)
        profile_id = task_memory.get("gate_profile") or config["default_gate_profile"]
        version = task_memory.get("gate_profile_version", config["default_gate_profile_version"])
        overrides = task_memory.get("gate_overrides")
        gates, _, _ = resolve_effective_gates(
            skill, profile_id, version, overrides, config.get("gate_overrides")
        )
        if not task_is_complete(task_memory, gates):
            return False
    return True


def resolve_scope_gates(
    state_dir: Path,
    skill: Path,
    scope: str,
    phase_id: str | None = None,
    task_id: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any], list[str]]:
    impl = read_implementation_memory(state_dir)
    config = implementation_config(impl, skill)
    errors: list[str] = []
    context: dict[str, Any] = {"implementation": impl, "config": config}

    if scope == "finalization":
        fin = impl.get("finalization", {})
        profile_id = fin.get("gate_profile", "finalization")
        version = fin.get("gate_profile_version", 1)
        overrides = fin.get("gate_overrides")
        gates, gate_errors, profile = resolve_effective_gates(
            skill, profile_id, version, overrides, config.get("gate_overrides")
        )
        errors.extend(gate_errors)
        context["profile"] = profile
        context["memory"] = fin
        return gates, context, fin, errors

    if not phase_id:
        raise ValueError("phase_id required for task/phase scope")

    phase_memory = read_phase_memory(state_dir, phase_id)
    context["phase_memory"] = phase_memory

    if scope == "phase":
        phase_gates = phase_memory.get("phase_gates", {})
        profile_id = phase_gates.get("gate_profile", "standard-phase")
        version = phase_gates.get("gate_profile_version", 1)
        overrides = phase_memory.get("phase_gate_overrides") or phase_gates.get("gate_overrides")
        gates, gate_errors, profile = resolve_effective_gates(
            skill, profile_id, version, overrides, config.get("gate_overrides")
        )
        errors.extend(gate_errors)
        context["profile"] = profile
        context["memory"] = phase_gates
        return gates, context, phase_gates, errors

    if scope == "task":
        if not task_id:
            raise ValueError("task_id required for task scope")
        task_memory = read_task_memory(state_dir, phase_id, task_id)
        profile_id = task_memory.get("gate_profile") or config["default_gate_profile"]
        version = task_memory.get(
            "gate_profile_version", config["default_gate_profile_version"]
        )
        overrides = task_memory.get("gate_overrides")
        gates, gate_errors, profile = resolve_effective_gates(
            skill, profile_id, version, overrides, config.get("gate_overrides")
        )
        errors.extend(gate_errors)
        context["profile"] = profile
        context["memory"] = task_memory
        context["task_memory"] = task_memory
        return gates, context, task_memory, errors

    raise ValueError(f"unknown scope: {scope}")


def next_incomplete_gate(
    gates: list[dict[str, Any]],
    completed: list[str] | set[str],
    blocked: list[str] | set[str],
) -> dict[str, Any] | None:
    completed_set = set(completed or [])
    blocked_set = set(blocked or [])
    for gate in gates:
        gate_id = gate["id"]
        if gate_id in blocked_set:
            continue
        if gate.get("required", True) and gate_id not in completed_set:
            return gate
    return None


def determine_active_work(state_dir: Path, skill: Path) -> dict[str, Any]:
    """Scan all phases/tasks in order and return the first incomplete required gate.

    Pointer-independent: correctness does not rely on plan.current_phase /
    plan.current_task being advanced by another step. The pointer is treated as a
    progress hint only, so the orchestration loop can never stall at a task or
    phase boundary.
    """
    impl = read_implementation_memory(state_dir)
    config = implementation_config(impl, skill)

    for phase_id in phase_ids(impl):
        phase_memory = read_phase_memory(state_dir, phase_id)

        # 1) Task gates, in order, for this phase.
        for task_id in phase_task_ids(phase_memory):
            task_memory = read_task_memory(state_dir, phase_id, task_id)
            profile_id = task_memory.get("gate_profile") or config["default_gate_profile"]
            version = task_memory.get(
                "gate_profile_version", config["default_gate_profile_version"]
            )
            gates, errors, _ = resolve_effective_gates(
                skill,
                profile_id,
                version,
                task_memory.get("gate_overrides"),
                config.get("gate_overrides"),
            )
            if errors:
                return {"scope": "error", "errors": errors}
            gate = next_incomplete_gate(
                gates,
                task_memory.get("completed_gates", []),
                task_memory.get("blocked_gates", []),
            )
            if gate:
                return {
                    "scope": "task",
                    "phase": phase_id,
                    "task": task_id,
                    "gate": gate,
                    "memory": task_memory,
                    "gates": gates,
                }

        # 2) All tasks in this phase done -> phase closeout gates.
        phase_gates_block = phase_memory.get("phase_gates", {})
        pg_profile = phase_gates_block.get("gate_profile", "standard-phase")
        pg_version = phase_gates_block.get("gate_profile_version", 1)
        pg_overrides = phase_memory.get("phase_gate_overrides") or phase_gates_block.get(
            "gate_overrides"
        )
        pg_gates, pg_errors, _ = resolve_effective_gates(
            skill, pg_profile, pg_version, pg_overrides, config.get("gate_overrides")
        )
        if pg_errors:
            return {"scope": "error", "errors": pg_errors}
        pg_gate = next_incomplete_gate(
            pg_gates,
            phase_gates_block.get("completed_gates", []),
            phase_gates_block.get("blocked_gates", []),
        )
        if pg_gate:
            return {
                "scope": "phase",
                "phase": phase_id,
                "task": None,
                "gate": pg_gate,
                "memory": phase_gates_block,
                "gates": pg_gates,
            }

    # 3) All phases done -> finalization gates.
    fin = impl.get("finalization", {})
    fin_profile = fin.get("gate_profile", "finalization")
    fin_version = fin.get("gate_profile_version", 1)
    fin_gates, fin_errors, _ = resolve_effective_gates(
        skill, fin_profile, fin_version, fin.get("gate_overrides"), config.get("gate_overrides")
    )
    if fin_errors:
        return {"scope": "error", "errors": fin_errors}
    fin_gate = next_incomplete_gate(
        fin_gates, fin.get("completed_gates", []), fin.get("blocked_gates", [])
    )
    if fin_gate:
        return {
            "scope": "finalization",
            "phase": None,
            "task": None,
            "gate": fin_gate,
            "memory": fin,
            "gates": fin_gates,
        }

    return {"scope": "done", "may_stop": True}


def format_gate_result(
    state_dir: Path,
    skill: Path,
    active: dict[str, Any],
) -> dict[str, Any]:
    if active.get("scope") == "error":
        return {"ok": False, "errors": active.get("errors", []), "may_stop": False}

    if active.get("scope") == "done":
        return {"ok": True, "may_stop": True, "message": "all gates complete"}

    if active.get("scope") == "advance_phase":
        return {
            "ok": True,
            "may_stop": False,
            "action": "advance_phase",
            "from_phase": active.get("from_phase"),
            "phase": active.get("phase"),
        }

    if active.get("scope") == "advance_task":
        return {
            "ok": True,
            "may_stop": False,
            "action": "advance_task",
            "phase": active.get("phase"),
            "from_task": active.get("from_task"),
            "task": active.get("task"),
        }

    scope = active["scope"]
    gate = active["gate"]
    phase_id = active.get("phase")
    task_id = active.get("task")
    instruction_rel = gate.get("instruction", default_instruction_for_gate(gate["id"]))
    instruction_path = resolve_instruction_path(skill, instruction_rel)
    evidence = evidence_path_for_gate(
        state_dir,
        scope=scope,
        phase_id=phase_id,
        task_id=task_id,
        gate=gate,
    )

    memory = active.get("memory", {})
    current_gate = memory.get("current_gate")
    if current_gate != gate["id"]:
        memory_hint = f"update current_gate to {gate['id']} before executing"
    else:
        memory_hint = None

    attempts = gate_attempt_count(memory, gate["id"])

    return {
        "ok": True,
        "may_stop": False,
        "scope": scope,
        "phase": phase_id,
        "task": task_id,
        "gate": gate["id"],
        "required": gate.get("required", True),
        "instruction": str(instruction_path),
        "instruction_rel": instruction_rel,
        "evidence_path": str(evidence),
        "skill": gate.get("default_delegate"),
        "action": gate.get("action"),
        "default_delegate": gate.get("default_delegate"),
        "profile_id": active.get("profile", {}).get("id") if "profile" in active else None,
        "memory_hint": memory_hint,
        "attempts": attempts,
        "attempts_remaining": max(0, MAX_GATE_ATTEMPTS - attempts),
        "max_attempts": MAX_GATE_ATTEMPTS,
        "completed_gates": memory.get("completed_gates", []),
        "blocked_gates": memory.get("blocked_gates", []),
    }
