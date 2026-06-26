#!/usr/bin/env python3
"""Find the next plan branch to run in a branched ExecPlan.

`may_stop: true` from next_gate.py means ONE branch's implementation-state is
done — NOT the whole feature. A branched plan (my-plan-writer index) looks like:

    plans/<topic>/
      index.md
      <branch-a>/plan.md + implementation-state/
      <branch-b>/plan.md + implementation-state/

This returns the next branch whose plan is not yet `complete` (in index.md
order), with the implementation-state path to run next. Use it as the OUTER
loop around the gate loop: run gates to may_stop, then next_branch again, until
`all_done: true`.

Single-plan layout (plans/<topic>/implementation-state, no branch subdirs) is
handled too: it reports that one plan.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gate_lib import load_yaml  # noqa: E402


def branch_status(branch_dir: Path) -> str:
    mem = branch_dir / "implementation-state" / "implementation.memory.yml"
    if not mem.exists():
        return "unscaffolded"
    try:
        return (load_yaml(mem).get("plan", {}) or {}).get("status") or "unknown"
    except Exception:
        return "unreadable"


def find_branches(plans_root: Path) -> list[Path]:
    """A branch = an immediate subdir containing plan.md."""
    return [p for p in sorted(plans_root.iterdir()) if p.is_dir() and (p / "plan.md").exists()]


def index_order(plans_root: Path, branches: list[Path]) -> list[Path]:
    """Order branches by first appearance in index.md; unlisted go last."""
    idx = plans_root / "index.md"
    if not idx.exists():
        return branches
    try:
        text = idx.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return branches

    def pos(b: Path) -> int:
        i = text.find(b.name)
        return i if i >= 0 else 10**9

    return sorted(branches, key=pos)


def next_branch(plans_root: Path) -> dict:
    plans_root = Path(plans_root)
    branches = index_order(plans_root, find_branches(plans_root))

    if not branches:  # single-plan layout
        mem = plans_root / "implementation-state" / "implementation.memory.yml"
        if not mem.exists():
            return {"all_done": True, "total": 0, "note": "no branches and no implementation-state found"}
        st = branch_status(plans_root)
        if st == "complete":
            return {"all_done": True, "total": 1}
        return {"state": str(plans_root / "implementation-state"), "branch": plans_root.name,
                "status": st, "remaining": 1, "completed": 0, "total": 1}

    statuses = [(b, branch_status(b)) for b in branches]
    incomplete = [(b, s) for b, s in statuses if s != "complete"]
    total = len(branches)
    if not incomplete:
        return {"all_done": True, "total": total}
    b, s = incomplete[0]
    return {
        "state": str(b / "implementation-state"),
        "branch": b.name,
        "status": s,
        "remaining": len(incomplete),
        "completed": total - len(incomplete),
        "total": total,
        "order": [x.name for x in branches],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Next plan branch to run")
    ap.add_argument("--plans-root", type=Path, required=True, help="Plan topic dir (holds index.md + branch subdirs)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if not args.plans_root.is_dir():
        print(f"error: plans-root not found: {args.plans_root}", file=sys.stderr)
        return 1
    res = next_branch(args.plans_root)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        import yaml
        print(yaml.dump(res, default_flow_style=False, sort_keys=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
