# Gate: verify_gates

The enforcement backstop. Before anything else in finalization, prove that **every required per-task and per-phase gate actually ran** — recorded, with an evidence file, and the evidence is **real**. `verify_gates.py` validates evidence **content**, not just existence: it rejects stub phrases, header-only/thin evidence, identical auto-stamped bodies reused across gates, `code_review` without BASE/HEAD SHAs + findings, `mcp_review` without a reviewId, `tdd_baseline` without RED proof, and runs where most `mcp_review` gates are "degraded". This is what stops bulk implementation + fabricated evidence from shipping unreviewed.

## Steps

1. Run:

   ```bash
   python3 ~/.agents/skills/my-subagent-engineer/scripts/verify_gates.py --state <implementation-state>
   ```

2. **If it FAILS (exit 1):** do NOT proceed to `full_suite_validation`, `finish_branch`, or a PR. The output lists every task/phase whose gates were not run with evidence (e.g. `code_review — not completed`). For each missing gate, **go back and run it now** through the normal loop — `next_gate.py` → execute the gate → `check_gate.py` → `update_gate.py --complete --evidence ...` — until `verify_gates.py` passes. Reviews are not optional and are never backfilled as empty evidence.

3. **If it PASSES:** record evidence and continue finalization.

## Evidence

Write `evidence/finalization/verify-gates.md` with the verify_gates summary (pass, or the gates that were missing and have now been completed).

## Why this gate exists

A green test suite is not a review. `verify_gates.py` is the only thing that mechanically distinguishes "implemented + tested" from "implemented + reviewed through the gate pipeline." If this gate is red, the work is not done — regardless of how many tests pass.
