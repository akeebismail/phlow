# Gate: finish_branch

Invoke finishing workflow once after all phases.

## Steps

1. **Gate verification (hard precondition):** confirm `verify_gates.py` passed (the `verify_gates` finalization gate). Re-run it if unsure: `python3 ~/.agents/skills/my-subagent-engineer/scripts/verify_gates.py --state <implementation-state>`. If it fails, STOP — run the missing `code_review` / `mcp_review` / etc. gates first. Never push or open a PR while any required gate is unreviewed.
2. **Branch assertion:** if `implementation.memory.yml` has a `worktree.branch_name`, confirm `git rev-parse --abbrev-ref HEAD` equals it. On mismatch, STOP — do not commit, push, or open a PR from the wrong branch.
3. Load `superpowers:finishing-a-development-branch`; it pushes `worktree.branch_name` and opens the PR.
4. PR body must include: spec/plan links, per-phase summary table, phase reports, global validation, unresolved items, test plan checklist, and all blocked gates (`blocked_gates` + `*.blocked.md`).

## Evidence

Write `evidence/finalization/finish-branch.md` with branch and PR URL.
