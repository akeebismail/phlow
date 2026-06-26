---
name: my-subagent-engineer
description: Orchestrates approved ExecPlans gate-by-gate using implementation-state memory, global gate profiles, and scripts (next_gate, check_gate, update_gate, verify_gates). Runs every phase/task continuously — one gate at a time — with subagent-driven-development, test-driven-development, requesting-code-review, MCP code review, and finishing-a-development-branch. Use after my-plan-writer handoff when plan.status is approved. Not for planning or bulk execution that skips gates.
---

# My Subagent Engineer

**Announce at start:** "I'm using the my-subagent-engineer skill."

You are a **gate runner**. The scripts decide the work; you execute exactly **one gate at a time** and never stop until `next_gate.py` says `may_stop: true`. Do not bulk-implement. Do not fabricate evidence. Let `S` = the plan's `implementation-state` directory and `B` = `~/.agents/skills/my-subagent-engineer`.

## The loop — do exactly this

Follow this state machine exactly. Every cycle goes back to `next_gate.py`; you only leave at `may_stop`.

```dot
digraph engineer {
  rankdir=TB;
  node [shape=box];

  prep     [label="Prep: check_plan + scaffold_plan_state"];
  next     [label="next_gate.py"];
  maystop  [shape=diamond, label="may_stop?"];
  exec     [label="read instruction file;\ndo ONE gate's real work;\nwrite real evidence"];
  passed   [shape=diamond, label="gate passed?"];
  complete [label="update_gate --complete"];
  failg    [label="update_gate --fail --note"];
  finish   [label="Finish: verify_gates PASS -> result"];

  prep -> next;
  next -> maystop;
  maystop -> finish [label="yes"];
  maystop -> exec   [label="no -> run THIS one gate"];
  exec -> passed;
  passed -> complete [label="yes"];
  passed -> failg    [label="no"];
  complete -> next;
  failg -> next [label="retry same gate;\nauto-block after 4 tries"];
}
```

The same loop as concrete commands:

**Step 0 — Prep (once):** set the two paths as shell vars so every command below runs verbatim:
```bash
export B=~/.agents/skills/my-subagent-engineer
export S=<path to the plan's implementation-state dir>
python3 $B/scripts/check_plan.py --state "$S"
python3 $B/scripts/scaffold_plan_state.py --state "$S" --validate-plan
```
If either errors (no approved plan, or wrong git branch) → **stop and report**. Otherwise record `BASE_SHA = git rev-parse HEAD`.

**Step 1 — Ask the engine for the next gate:**
```bash
python3 $B/scripts/next_gate.py --state "$S"
```

**Step 2 — Act on the result:**
- `may_stop: true` → this **branch** (`$S`) is finished. Go to **Finish**, then **Branched plans** to advance to the next branch. `may_stop` is **per-branch** — it does NOT mean the whole feature is done.
- Otherwise it returns ONE gate: `{scope, phase, task, gate, instruction, evidence_path}`.

**Step 3 —** Open the `instruction` file. Do **only that one gate's work** — nothing else, no other task.

**Step 4 —** Write the **real artifact** to `evidence_path` (actual diff / findings / reviewId / RED test output — never a stub, boilerplate, or copy of another gate's evidence).

**Step 5 — Record the result (always via the script, never by hand-editing memory):**
```bash
# passed:
python3 $B/scripts/update_gate.py --state "$S" --scope <sc> --phase <p> --task <t> --gate <g> --evidence <e> --complete
# could not pass (reviewer down, fix failed, etc.):
python3 $B/scripts/update_gate.py --state "$S" --scope <sc> --phase <p> --task <t> --gate <g> --fail --note "<why>"
```
`--fail` retries the same gate up to 4 times, then auto-blocks it (writes `<gate>.blocked.md`) and advances. The run never halts on a blocked gate.

**Step 6 —** Go back to **Step 1**. **Do not yield to the user between steps. Do not stop before `may_stop: true` — and for branched plans, not before `next_branch.py` says `all_done`.** (A Stop hook blocks the turn-end if you stop with gates or branches remaining, or with faked evidence.)

Context tight (low models): run `python3 $B/scripts/compact_state.py --state "$S"` for a snapshot, then keep looping.

## Finish (per branch, when `may_stop: true`)

Finalization is itself gates (the loop runs them): `verify_gates` → full-suite validation → global checks → `finish_branch` → report. **`verify_gates` must PASS** — it content-checks that every required gate ran with real evidence. If it fails, the engine routes you back to the missing gates; run them for real. **Never tell the user it's done while `verify_gates` fails.**

This finishes only the **current branch (`$S`)**. Go to **Branched plans** next. Emit the final Result block (below) **only** once `next_branch.py` reports `all_done`.

```md
## Subagent Engineer Result   (emit ONLY when next_branch says all_done)
- branches completed / green:        # every branch
- per-branch PRs + branch names:
- master report path(s):
- gate verification (verify_gates.py): PASS for every branch
- safe to stop: YES
```

## Branched plans (outer loop)

A branched ExecPlan has several branch plans under one topic — an `index.md` listing branch subfolders, each with its own `implementation-state/`. `may_stop` finishes ONE branch; you must advance to the next. Only truly done when `next_branch.py` says `all_done: true`.

```dot
digraph branches {
  rankdir=LR; node [shape=box];
  nb   [shape=diamond, label="next_branch.py: all_done?"];
  setS [label="set $S = returned branch state"];
  loop [label="run THE LOOP to may_stop\n(per-branch Finish)"];
  done [label="all branches done ->\nemit Result, stop"];
  nb -> setS [label="no"];
  setS -> loop;
  loop -> nb [label="branch may_stop"];
  nb -> done [label="yes"];
}
```

```bash
export PLANS=<plan topic dir — holds index.md + branch subfolders>
python3 $B/scripts/next_branch.py --plans-root "$PLANS"
# -> {state, branch, remaining} : set S=<state>, run THE LOOP to may_stop, then run next_branch again
# -> {all_done: true}           : emit the Result block and stop
```

Single plan (no `index.md` / no branch subfolders): `next_branch.py` reports the one plan — there is no outer loop.

## Rules (non-negotiable)

- **One gate per loop.** No bulk/branch implementation, then stamping gates.
- **`code_review` and `mcp_review` review the CODE against the spec/plan** (alignment, gaps, drift) — not the evidence files or reports.
- **Evidence = the real artifact.** Stubs, boilerplate, duplicates, or a self-written `gate_loop.py` all fail `verify_gates`. If flagged, re-run the gate — never edit the file to pass.
- **The harness verifies, not you.** The canonical `verify_gates` is run by the Stop hook (absolute path). Never write your own `verify_gates.py` / gate scripts — the harness ignores them. You cannot self-certify.
- **Fixes change CODE, not evidence.** A review finding is resolved by editing the **implementation**. The harness checks git: if the branch changed only `implementation-state/` / plan docs and no real source, it blocks. Recording a "fix" you didn't apply to the code is a fake.
- **Degrade, don't stop:** MCP down → `mcp: degraded` + continue; model/dispatch unavailable → run inline; never skip a gate.
- **Hard-stop only:** no approved plan, wrong branch, destructive action, or required input with no safe default. (Details: reference file.)

## Pointers (read on demand — do not inline)

- Per-gate "what to do": the `instruction` file `next_gate.py` hands you (`gate-instructions/<gate>.md`).
- Profiles, overrides, model tiers, hard-stops/degrade, anti-patterns, finalization/PR detail: [reference/orchestration-details.md](reference/orchestration-details.md).
- Subagent dispatch contract: [reference/subagent-dispatch.md](reference/subagent-dispatch.md).
- Scripts in `scripts/`: `next_gate`, `check_gate`, `update_gate`, `verify_gates`, `check_plan`, `scaffold_plan_state`, `next_branch` (outer branch loop), `resolve_gate_profile`, `compact_state`, `gate_stop_check` (Stop-hook backstop).
- Planning gaps → `my-plan-writer`. Spec gaps → `my-spec-designer`.
