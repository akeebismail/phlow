#!/usr/bin/env python3
"""Stop-hook backstop: refuse to end the turn while a plan is marked complete
but its gates are not real.

Harness-enforced (not model-enforced): scans for implementation-state dirs under
the cwd, and for any plan whose status is `complete` but `verify_gates` fails,
emits a Stop-hook block so the harness keeps the turn going and feeds the failure
back to the model. The model cannot skip this — the harness runs it.

Reads the hook payload on stdin. Honors `stop_hook_active` to avoid loops.
Always exits 0 (block is signaled via JSON on stdout), so a bug here never wedges
the agent.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from _gate_lib import branch_source_changes, determine_active_work, load_yaml, skill_root
    from verify_gates import verify
    from next_branch import next_branch
except Exception:  # pragma: no cover - never wedge the agent
    sys.exit(0)

# `complete` plans must pass verify_gates (no faked finish). `active` plans must
# have no work left (no stopping mid-run). Both gated by recency + loop guards so
# unrelated sessions and genuine pauses are not trapped.
COMPLETE_STATUSES = {"complete"}
ACTIVE_STATUSES = {"in_progress", "implementing", "approved"}

# Only enforce on a plan finalized recently (i.e. "just declared done" in this
# session). Prevents a global Stop hook from trapping unrelated sessions that
# merely happen to sit near an old completed plan.
RECENT_SECONDS = 1800

PRUNE_DIRS = {".git", "node_modules", "target", "dist", "build", ".venv", "venv", "__pycache__", ".mypy_cache"}
MAX_DEPTH = 9


def find_states(root: Path) -> list[Path]:
    states: list[Path] = []
    root_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).parts) - root_depth
        if depth > MAX_DEPTH:
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if d not in PRUNE_DIRS]
        if "implementation.memory.yml" in filenames:
            states.append(Path(dirpath))
    return states


def main() -> int:
    # --format claude (default): exit 0 + {"decision":"block","reason":...}
    # --format cursor:           exit 2 + {"continue":true,"agent_message":...}
    fmt = "claude"
    argv = sys.argv
    if "--format" in argv:
        try:
            fmt = argv[argv.index("--format") + 1]
        except IndexError:
            fmt = "claude"

    payload = {}
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    # Loop guard: if we already blocked once this stop-sequence, allow the stop.
    if payload.get("stop_hook_active"):
        return 0

    try:
        skill = skill_root()
        root = Path.cwd()
    except Exception:
        return 0

    blocks: list[str] = []  # one message per offending plan
    flagged_roots: set = set()  # dedupe branch-remaining messages per plans-root
    for state in find_states(root):
        try:
            impl = load_yaml(state / "implementation.memory.yml")
        except Exception:
            continue
        status = (impl.get("plan", {}) or {}).get("status")
        if status not in COMPLETE_STATUSES and status not in ACTIVE_STATUSES:
            continue
        try:  # recency guard — only plans touched this session
            if time.time() - (state / "implementation.memory.yml").stat().st_mtime > RECENT_SECONDS:
                continue
        except OSError:
            continue

        if status in COMPLETE_STATUSES:
            try:
                res = verify(state, skill)
            except Exception:
                res = None
            if res is not None and not res.get("ok"):
                reviews = ", ".join(res.get("missing_review_gates") or []) or "n/a"
                msg = [f"{state}: marked COMPLETE but gate verification FAILED — not actually reviewed (review gates: {reviews})."]
                for f in res["findings"][:6]:
                    loc = (f.get("phase") or "") + (f"/{f['task']}" if f.get("task") else "")
                    msg.append(f"    - {f['scope']} {loc}: {f['gate']} — {f['issue']}")
                if res["total_missing"] > 6:
                    msg.append(f"    ... and {res['total_missing'] - 6} more")
                msg.append("    -> Re-run those gates with REAL evidence (code_review findings+SHAs, mcp_review reviewId, tdd RED). No fabrication/auto-stamping.")
                blocks.append("\n".join(msg))
            # Git reality: a complete branch must have real source changes, not just evidence.
            try:
                base_sha = (impl.get("implementation", {}) or {}).get("base_sha")
                ok_src, detail, _src = branch_source_changes(state, base_sha)
                if not ok_src:
                    blocks.append(
                        f"{state}: marked COMPLETE but {detail}.\n"
                        f"    -> Reviews/fixes must change the CODE (source files), not evidence/*.md. "
                        f"Apply the findings to the implementation, then re-run the review gates."
                    )
            except Exception:
                pass
            # Branched plan: this branch is done but others remain → do not stop.
            try:
                root_dir = state.parent.parent.resolve()
                nb = next_branch(state.parent.parent) if root_dir not in flagged_roots else {}
                if not nb.get("all_done") and nb.get("total", 0) > 1 and nb.get("state"):
                    if Path(nb["state"]).resolve() != state.resolve():
                        flagged_roots.add(root_dir)
                        blocks.append(
                            f"{state}: branch COMPLETE, but {nb['remaining']} of {nb['total']} branches remain "
                            f"(may_stop is per-branch, NOT the whole feature).\n"
                            f"    next branch: {nb['branch']} -> {nb['state']}\n"
                            f"    -> set S to that state and run THE LOOP until next_branch reports all_done."
                        )
            except Exception:
                pass
        else:  # active plan — did the agent stop with work still pending?
            try:
                active = determine_active_work(state, skill)
            except Exception:
                continue
            if active.get("scope") in ("done", "error"):
                continue
            gate = active.get("gate") or {}
            gid = gate.get("id") if isinstance(gate, dict) else gate
            loc = (active.get("phase") or "") + (f"/{active.get('task')}" if active.get("task") else "")
            blocks.append(
                f"{state}: plan still IN PROGRESS with unfinished gates — do NOT stop.\n"
                f"    next gate: {active.get('scope')} {loc} {gid}\n"
                f"    -> Run next_gate.py and continue ONE gate at a time until may_stop: true."
            )

    if not blocks:
        return 0  # allow the stop

    reason = ("BLOCKED — the my-subagent-engineer run is unfinished or not honestly reviewed:\n\n"
              + "\n\n".join(blocks))
    if fmt == "cursor":
        print(json.dumps({
            "continue": True,
            "agent_message": reason,
            "user_message": "Finishing blocked: gate verification failed — reviews are missing or fabricated.",
        }))
        return 2  # Cursor: non-zero (2) blocks the stop
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0  # Claude Code: block is signaled via JSON, exit 0


if __name__ == "__main__":
    raise SystemExit(main())
