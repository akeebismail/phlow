#!/usr/bin/env python3
"""Verify every required gate actually ran — recorded, with evidence, and the
evidence is REAL (not a stub or auto-stamped boilerplate).

This is the enforcement backstop against bulk/branch-level implementation that
skips the per-task gate loop and then fabricates evidence files to pass a naive
existence check. It validates evidence CONTENT per gate type, detects identical
auto-stamped evidence, and flags a suspicious share of "degraded" MCP reviews.

Exit 0 only when every required task/phase gate is complete WITH substantive
evidence. Exit 1 (with a per-gate report) otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from _gate_lib import (
    branch_source_changes,
    evidence_path_for_gate,
    implementation_config,
    phase_ids,
    phase_task_ids,
    read_implementation_memory,
    read_phase_memory,
    read_task_memory,
    resolve_effective_gates,
    skill_root,
)

REVIEW_GATES = ("code_review", "mcp_review", "self_review", "final_tests", "tests_after_implementation", "tdd_baseline")

# Phrases that betray fabricated / placeholder evidence.
STUB_MARKERS = (
    "complete with real test evidence", "boilerplate", "placeholder", "stub",
    "tbd", "to be done", "auto-generated", "auto-completed", "autocompleted",
    "fill in", "fixme", "lorem ipsum", "n/a (auto", "gate_loop",
)
MIN_EVIDENCE_CHARS = 60  # substantive content beyond the header fields
HEADER_RE = re.compile(r"^\s*[-*]?\s*(gate|scope|phase|task|status|id)\s*:", re.I)


def evidence_body(text: str) -> str:
    """Content minus the standard `- gate:/scope:/phase:/task:` header lines."""
    return "\n".join(l for l in text.splitlines() if not HEADER_RE.match(l)).strip()


# reviewId substrings that betray a self-invented id rather than a real MCP one
FAKE_REVIEW_IDS = ("inline", "synthetic", "self", "manual", "fake", "placeholder", "local", "none", "n/a")


def content_issue(gate_id: str, text: str) -> str | None:
    low = text.lower()
    for marker in STUB_MARKERS:
        if marker in low:
            return f"stub/fabricated evidence (contains '{marker}')"
    body = evidence_body(text)
    if len(body) < MIN_EVIDENCE_CHARS:
        return "evidence too thin — header only, no substantive content"

    if gate_id == "code_review":
        if not re.search(r"\b[0-9a-f]{7,40}\b", text) and "sha" not in low:
            return "code_review evidence missing BASE/HEAD SHAs"
        if not re.search(r"critical|important|finding|no findings|none found|nit", low):
            return "code_review evidence missing a findings section"
        # Must come from an actual reviewer, not a self-written summary table.
        if not re.search(r"requesting-code-review|code-reviewer|review-bugbot|bugbot|reviewer subagent|review[_ ]?id", low):
            return ("code_review evidence does not reference a real reviewer "
                    "(requesting-code-review / bugbot / a reviewId) — a self-written summary is not a code review")

    elif gate_id == "mcp_review":
        m = re.search(r"review[_ ]?id\s*[:=]?\s*([A-Za-z0-9_\-]+)", text, re.I)
        if not m and "degraded" not in low:
            return "mcp_review evidence missing a reviewId (or a recorded degraded reason)"
        if m:
            rid = m.group(1).lower()
            if any(bad in rid for bad in FAKE_REVIEW_IDS):
                return (f"mcp_review reviewId looks synthetic ('{m.group(1)}') — must be the real id from the "
                        "Reviewer MCP (submit_critique / get_critique_result), not a self-invented one")

    elif gate_id == "tdd_baseline":
        if re.search(r"behavior change\s*:\s*no\b", low):
            return None  # justified N/A: no behavior change
        has_cmd = re.search(r"pytest|cargo test|go test|npm (run )?test|jest|vitest|make [\w-]*test|python -m pytest|unittest", low)
        has_fail = re.search(r"\bfailed\b|assertionerror|assert |panicked|✗|exit (code )?1|\b\d+ failed\b|0 passed", low)
        if not (has_cmd and has_fail):
            return ("tdd_baseline evidence lacks a captured RED run (a real test command AND its failing output, "
                    "before implementation) — a retroactive prose claim is not evidence")
    return None


def check_scope(gates, completed, state_dir, *, scope, phase_id, task_id, acc):
    completed_set = set(completed or [])
    out = []
    for gate in gates:
        if not gate.get("required", True):
            continue
        gid = gate["id"]
        if gid not in completed_set:
            out.append({"gate": gid, "issue": "not completed"})
            continue
        ev = evidence_path_for_gate(state_dir, scope=scope, phase_id=phase_id, task_id=task_id, gate=gate)
        if not ev.exists():
            out.append({"gate": gid, "issue": "no evidence file", "expected": str(ev)})
            continue
        try:
            text = ev.read_text(encoding="utf-8", errors="replace")
        except OSError:
            out.append({"gate": gid, "issue": "evidence unreadable"})
            continue
        issue = content_issue(gid, text)
        if issue:
            out.append({"gate": gid, "issue": issue})
        acc.append({"gate": gid, "body": evidence_body(text), "low": text.lower()})
    return out


def verify(state_dir: Path, skill: Path) -> dict:
    impl = read_implementation_memory(state_dir)
    config = implementation_config(impl, skill)
    findings: list[dict] = []
    acc: list[dict] = []  # every present evidence file, for cross-file checks

    for phase_id in phase_ids(impl):
        phase_memory = read_phase_memory(state_dir, phase_id)
        for task_id in phase_task_ids(phase_memory):
            task_memory = read_task_memory(state_dir, phase_id, task_id)
            gates, errs, _ = resolve_effective_gates(
                skill,
                task_memory.get("gate_profile") or config["default_gate_profile"],
                task_memory.get("gate_profile_version", config["default_gate_profile_version"]),
                task_memory.get("gate_overrides"), config.get("gate_overrides"),
            )
            if errs:
                findings.append({"scope": "task", "phase": phase_id, "task": task_id, "gate": "(resolve)", "issue": "; ".join(errs)})
                continue
            for miss in check_scope(gates, task_memory.get("completed_gates", []), state_dir,
                                    scope="task", phase_id=phase_id, task_id=task_id, acc=acc):
                findings.append({"scope": "task", "phase": phase_id, "task": task_id, **miss})

        pgb = phase_memory.get("phase_gates", {})
        pg, perrs, _ = resolve_effective_gates(
            skill, pgb.get("gate_profile", "standard-phase"), pgb.get("gate_profile_version", 1),
            phase_memory.get("phase_gate_overrides") or pgb.get("gate_overrides"), config.get("gate_overrides"),
        )
        if not perrs:
            for miss in check_scope(pg, pgb.get("completed_gates", []), state_dir,
                                    scope="phase", phase_id=phase_id, task_id=None, acc=acc):
                findings.append({"scope": "phase", "phase": phase_id, "task": None, **miss})

    # Cross-file: identical bodies reused across many gates = auto-stamped boilerplate.
    body_counts = Counter(e["body"] for e in acc if e["body"])
    for body, n in body_counts.items():
        if n >= 3:
            sample = body.splitlines()[0][:60] if body else ""
            findings.append({"scope": "plan", "phase": None, "task": None, "gate": "(all)",
                             "issue": f"{n} evidence files share identical content (auto-stamped boilerplate): '{sample}'"})

    # Cross-file: too many mcp_review gates recorded as "degraded" = MCP not really consulted.
    mcp = [e for e in acc if e["gate"] == "mcp_review"]
    degraded = [e for e in mcp if "degraded" in e["low"]]
    if len(mcp) >= 2 and len(degraded) * 2 > len(mcp):
        findings.append({"scope": "plan", "phase": None, "task": None, "gate": "mcp_review",
                         "issue": f"{len(degraded)}/{len(mcp)} mcp_review gates are 'degraded' — Reviewer MCP likely not actually consulted"})

    # Git reality: real source must have changed on this branch, not just evidence.
    base_sha = (impl.get("implementation", {}) or {}).get("base_sha")
    try:
        ok_src, detail, _src = branch_source_changes(state_dir, base_sha)
        if not ok_src:
            findings.append({"scope": "plan", "phase": None, "task": None, "gate": "(source)", "issue": detail})
    except Exception:
        pass

    missing_reviews = sorted({f["gate"] for f in findings if f["gate"] in REVIEW_GATES})
    return {"ok": not findings, "total_missing": len(findings),
            "missing_review_gates": missing_reviews, "findings": findings}


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify all required gates ran with real evidence")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--skill-root", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    skill = skill_root(args.skill_root)
    state_dir = args.state.resolve()
    if not state_dir.is_dir():
        print(f"error: state directory not found: {state_dir}", file=sys.stderr)
        return 1

    try:
        result = verify(state_dir, skill)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    elif result["ok"]:
        print(f"gate verification PASSED: every required gate ran with real evidence ({state_dir})")
    else:
        print(f"gate verification FAILED: {result['total_missing']} gate issue(s)", file=sys.stderr)
        if result["missing_review_gates"]:
            print(f"  review gates implicated: {', '.join(result['missing_review_gates'])}", file=sys.stderr)
        for f in result["findings"][:60]:
            loc = (f.get("phase") or "") + (f"/{f['task']}" if f.get("task") else "")
            print(f"  - {f['scope']} {loc}: {f['gate']} — {f['issue']}", file=sys.stderr)
        if result["total_missing"] > 60:
            print(f"  ... and {result['total_missing'] - 60} more", file=sys.stderr)

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
