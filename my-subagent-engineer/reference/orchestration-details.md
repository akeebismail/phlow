# my-subagent-engineer — orchestration details

Reference for the gate engine. The SKILL.md has the loop you run; this file has the rules and tables you consult when needed. Read the section you need; you do not need all of it every run.

## Layers

| Layer | Location | Holds |
|-------|----------|-------|
| Global skill | `gate-profiles/`, `gate-instructions/`, `scripts/` | How implementation works |
| Plan state | `implementation-state/` | What this plan needs done |
| Phase/task memory | `phase.memory.yml`, `*.memory.yml` | Current gate, overrides, evidence refs |
| Evidence | `implementation-state/evidence/` | Proof each gate ran |

Task memory references a profile; it never copies the gate list:

```yaml
gate_profile: standard-implementation
gate_profile_version: 1
```

Override inheritance: **global profile → project (`implementation.memory.yml`) → phase → task**.

## Hard stops (the only reasons to stop before `may_stop: true`)

1. No approved plan → `STOP → my-plan-writer`.
2. Script error from malformed memory/override that blocks `next_gate.py` — fix the memory, then resume.
3. Destructive action outside plan scope.
4. Required input missing with no safe default.

A gate that keeps failing is NOT a hard stop: `update_gate --fail` retries up to 4 attempts, then auto-blocks with a `<gate>.blocked.md` report and the flow advances. Blocked gates are surfaced in the finalization PR.

## Degrade, do not stop

- Reviewer MCP unavailable/failed/`running` after one poll → record `mcp: degraded` and continue.
- Subagent dispatch or model tier unavailable → run the gate **inline** with the same skills; never skip it.
- Degrading means a lesser model — never a skipped gate.

## Gate profiles

| Profile | Use |
|---------|-----|
| `standard-implementation` | Default code tasks |
| `standard-phase` | After all tasks in a phase |
| `finalization` | verify_gates → full suite → global checks → finish-branch/PR |
| `docs-only` | Documentation-only changes |
| `review-fix` | Targeted fix cycles |

Resolve the effective list: `python3 ~/.agents/skills/my-subagent-engineer/scripts/resolve_gate_profile.py --state <S> --scope task --phase <p> --task <t>`.

### Overrides (declarative only — never freeform prose)

```yaml
gate_overrides:
  add_after:
    implementation:
      - id: migration_safety_review
        instruction: gate-instructions/migration-safety-review.md
        required: true
  skip:
    - mcp_review
  reason:
    mcp_review: "Local MCP unavailable; degraded review recorded."
```

A `skip` without a matching `reason.<gate_id>` fails script validation. Pin `gate_profile_version` for reproducibility; omit to use the latest profile file.

## Skill routing / model tiers

Model tiers are **preferences, not preconditions**. If the named model is unavailable, fall back `gpt-5.5-high → gpt-5.5-medium → composer-2.5-fast → any available` and record what you used. Never auto-select `gpt-5.5-extra-high`. Model unavailability is never a reason to skip a step.

| Gate / activity | Skill | Model |
|-----------------|-------|-------|
| `implementation` | `superpowers:subagent-driven-development` | `composer-2.5-fast` |
| Behavior validation (TDD) | `superpowers:test-driven-development` | implementer |
| Unexpected failures | `superpowers:systematic-debugging` | `medium`; `high` for security/data |
| `code_review` | `superpowers:requesting-code-review` | `high`; `medium` mechanical only |
| `mcp_review` | Reviewer MCP (`workflowStage: review`) on the code diff | `high` |
| Domain work | task `domain_skill` | per skill; review at `high` |
| `finish_branch` | `superpowers:finishing-a-development-branch` | `medium` |

Subagent dispatch contract (Required-skills block, model per dispatch): [subagent-dispatch.md](subagent-dispatch.md).

## Per-task gate order (standard-implementation)

`next_gate.py` hands you these in order — you do not choose the sequence:

```dot
digraph task_gates {
  rankdir=LR;
  node [shape=box];
  enrich_task -> route_task -> tdd_baseline -> implementation ->
  self_review -> self_review_fixes -> tests_after_implementation ->
  code_review -> code_review_fixes -> mcp_review -> mcp_review_fixes ->
  final_tests -> task_report;
  mcp_review_fixes -> tests_after_implementation [label="if a fix changed code\n(re-run tests + review, <=4 tries)"];
}
```

`code_review` and `mcp_review` review the **code against the spec/plan** (alignment/correctness), not the evidence files or reports.

After all tasks in a phase: `standard-phase` gates (`phase_tests → phase_code_review → phase_mcp_review → phase_report`). After all phases: the `finalization` profile.

## Finalization & PR

`finalization` profile order: `verify_gates → full_suite_validation → global_checks → finish_branch → finalization_report`.

- Before `finish_branch`, confirm `git rev-parse --abbrev-ref HEAD` == `worktree.branch_name`. Mismatch → stop; never push from the wrong branch.
- PR body: spec/plan links, per-phase table, phase reports, global validation, unresolved items, test plan, and **all blocked gates** (`blocked_gates` + `*.blocked.md`).

## Anti-patterns

- Bulk/branch-level implementation, then stamping gates (implement+test → jump to next task)
- Writing/running a custom script (e.g. `gate_loop.py`) to bulk-complete or auto-stamp gates
- Fabricating evidence — one-line stubs, boilerplate, duplicated bodies — to pass `verify_gates`
- Recording `mcp_review` as "degraded" across most tasks instead of consulting the MCP
- "Fixing" evidence filenames/paths instead of re-running the gate
- `mcp_review`/`code_review` reviewing evidence/reports instead of the code vs spec
- Treating a green test suite as a substitute for `code_review` / `mcp_review`
- Copying gate profiles into task memory; freeform `custom_workflow` prose instead of `gate_overrides`
- Skipping a gate without a scripted `reason`, or because the preferred model is unavailable
- Stopping between green tasks/phases; final response while `next_gate.py` says `may_stop: false`
