---
name: my-plan-writer
description: Use after approved spec(s) exist and before implementation. Wraps superpowers:writing-plans to create ExecPlans, route clarifications through Reviewer MCP, scaffold and enrich implementation-state YAML memories, then require user approval before handoff to my-subagent-engineer. Use when specs are approved and implementation planning plus executable phase/task memory must be prepared. Not for coding or executing implementation.
---

# My Plan Writer

**Announce at start:** "I'm using the my-plan-writer skill."

Wraps: `superpowers:writing-plans`

Do not replace `writing-plans`. Invoke it where supported. If skill invocation is unavailable, follow the installed `writing-plans` instructions manually.

**Overrides when this skill is active:**

- Do not invoke implementation skills. After validation passes and user approves, next step is `my-subagent-engineer` only.
- Do not modify application code, create commits, or create PRs.
- Do not pause for user approval during produce, critique, or memory steps. Run the full planning pipeline autonomously.
- Do not answer `writing-plans` clarifying questions from guesswork. Route each question to Reviewer MCP.
- Match spec layout: branched approved specs -> branched plans; never one generic plan covering unrelated domains.
- Do not manually write full phase/task implementation memory. Scaffold with scripts, then enrich.
- Carry the spec's **Schema Impact**: reuse/extend existing tables and models by default; plan a new table/model only when the approved spec's Schema Impact justifies it. Data-touching tasks reference the existing schema and the required migrations.
- Tasks must be **detailed and self-contained** (see **Task precision & self-containment**): the implementer — including a fast model — executes each with zero assumptions and no drift.
- Do not dispatch `my-subagent-engineer` until all plans and implementation-state memories pass validation and user approves the complete plan set.
- Read global `../workflow-reference/PLANS.md`, then repo `AGENTS.md`, repo-local `PLANS.md` overrides when present, and feature docs.

---

## Top-level flow

```dot
digraph plan_top {
    rankdir=TB;

    "Prep" [shape=box];
    "Spec branched?" [shape=diamond];
    "Produce single plan" [shape=box];
    "For each branch: produce plan" [shape=box];
    "Critique + gate" [shape=box];
    "Write outline.yml" [shape=box];
    "Scaffold state" [shape=box];
    "Enrich memory" [shape=box];
    "Validate memory" [shape=box];
    "Validation ok?" [shape=diamond];
    "Write plans index.md" [shape=box];
    "Finalize (waiting)" [shape=box];
    "Stop" [shape=box];
    "User approval" [shape=box];
    "Handoff" [shape=box];

    "Prep" -> "Spec branched?";
    "Spec branched?" -> "Produce single plan" [label="no"];
    "Spec branched?" -> "For each branch: produce plan" [label="yes"];
    "Produce single plan" -> "Critique + gate";
    "For each branch: produce plan" -> "Critique + gate";
    "Critique + gate" -> "Write outline.yml" [label="pass"];
    "Critique + gate" -> "Produce single plan" [label="fail, revise"];
    "Write outline.yml" -> "Scaffold state";
    "Scaffold state" -> "Enrich memory";
    "Enrich memory" -> "Validate memory";
    "Validate memory" -> "Validation ok?";
    "Validation ok?" -> "Enrich memory" [label="no"];
    "Validation ok?" -> "Write plans index.md" [label="yes, branched"];
    "Validation ok?" -> "Finalize (waiting)" [label="yes, single"];
    "Write plans index.md" -> "Finalize (waiting)";
    "Finalize (waiting)" -> "Stop";
    "Stop" -> "User approval" [label="user responds"];
    "User approval" -> "Handoff" [label="approved"];
    "User approval" -> "Critique + gate" [label="rejected"];
    "Handoff" -> "Stop";
}
```

Produce = `writing-plans` with MCP-routed questions + domain skills per milestone + ExecPlan file(s).

Memory steps = outline -> scaffold script -> enrich -> validate script.

Autonomous pipeline ends at `Finalize (waiting) -> Stop`. User approval is the only human gate before `my-subagent-engineer`.

---

## Skill assets

```text
.cursor/skills/my-plan-writer/
  SKILL.md
  templates/
    implementation-outline.example.yml
    implementation.memory.template.yml
    phase.memory.template.yml
    task.memory.template.yml
  scripts/
    scaffold_implementation_state.py
    validate_implementation_state.py
```

Requires: `pip install pyyaml`

---

## Branched plans

When approved specs use:

```text
docs/superpowers/specs/YYYY-MM-DD-<topic>/
  index.md
  <core-domain-name>/design.md
```

Write plans as:

```text
docs/superpowers/plans/YYYY-MM-DD-<topic>/
  index.md
  <core-domain-name>/
    plan.md
    implementation-outline.yml
    implementation-state/
      implementation.memory.yml
      phases/
        phase-01/
          phase.memory.yml
          report.md
          tasks/
            task-01.memory.yml
```

Rules:

- Use the same `<core-domain-name>` folders as the approved spec tree.
- One `plan.md` per branch; no monolithic plan spanning all domains.
- Complete `produce -> critique -> gate -> [revise]*` per branch before the next unless user approves parallel drafts.
- `index.md` lists phases across branches, dependencies, plan paths, implementation-state paths, and handoff instructions for `my-subagent-engineer`.

Single approved spec may use:

```text
docs/superpowers/plans/YYYY-MM-DD-<feature-name>/
  plan.md
  implementation-outline.yml
  implementation-state/
```

If no approved spec exists: `STOP -> my-spec-designer`.

---

## Prep

- [ ] Approved spec path(s); user approval on spec set
- [ ] **Worktree guard:** if spec-design handed off `BRANCH_NAME` / `WORKTREE_PATH`, confirm you are inside it before writing anything:
  - `git rev-parse --abbrev-ref HEAD` equals `BRANCH_NAME`
  - `git rev-parse --show-toplevel` equals `WORKTREE_PATH`
  - If either mismatches → **STOP**; switch into the worktree (do not plan on the main checkout). If spec-design recorded `worktree: skipped:<reason>`, continue and carry that note forward.
- [ ] Read spec `index.md` if branched; read every approved `design.md`
- [ ] Read repo `AGENTS.md` (`targetPageId`), global `../workflow-reference/PLANS.md`, repo-local `PLANS.md` overrides if present, relevant docs
- [ ] Mirror spec layout under `docs/superpowers/plans/YYYY-MM-DD-<topic>/`
- [ ] Invoke `writing-plans`
- [ ] List branch order and cross-branch dependencies from spec index

---

## Task precision & self-containment

Plans exist so the implementer — often a fast/low-tier model — executes each task without guessing. Terse, vague, or oversized tasks cause wrong assumptions and drift. Carry the spec's detail all the way into each task.

### Rules

- **Carry the detail.** Never compress a detailed spec into a one-line task. Each task restates exactly what to do, where, and how it is verified.
- **Each task fully specifies:** exact files to change, function/type signatures, data shapes, inputs/outputs, error handling, and **concrete, testable acceptance criteria** (never "works correctly").
- **Mark boundaries:** files NOT to change and out-of-scope notes — explicit anti-drift fences.
- **No-assumptions rule:** if the implementer would have to assume anything, the task is underspecified — fix it before handoff.
- **Right-size:** each task is small and single-responsibility **and** fully specified. If a task is complex or entangled, split it. Many simple, unambiguous tasks beat one dense one.

---

## Produce

Using `writing-plans`, create ExecPlan(s).

- Route every clarification through MCP.
- Each branch `plan.md` must follow global/repo-local `PLANS.md` structure and only implement its branch `design.md`.
- Milestones must be phase-sized for `my-subagent-engineer` and low-model executable.
- Carry deletions, illegal patterns, and absence checks from the branch spec.

Each plan must include:

- [ ] Reference to approved spec path
- [ ] All global/repo-local `PLANS.md` sections
- [ ] Milestones with skill routing, scope, verification
- [ ] Schema Impact carried from spec (reuse decision; migrations/backfills for any new or changed table)
- [ ] Clarification log
- [ ] Reviewer MCP status
- [ ] Implementation memory path

Every milestone must include:

```md
#### Skill routing
- phase skill:
- domain skill:
- implementation delegate:
- code review delegate:
- mcp review required:
- why required:
- evidence expected:

#### Scope
- files to inspect:
- files to change:
- files not to change:

#### Verification
- tests:
- validation commands:
- replacement checks:
- absence checks:
- schema reuse / migration checks (for data-touching milestones):

#### Implementation memory
- phase id:
- phase memory:
- task memories:
- gate profile:
- gate profile version:
```

Default delegates:

```text
implementation: superpowers:subagent-driven-development
code_review: superpowers:requesting-code-review
```

---

## Clarifications -> Reviewer MCP

For each `writing-plans` question:

1. Prep: question verbatim, approved spec excerpt, plan draft so far, options.
2. Call `critique_plan` with `workflowStage`: `plan`, `targetPageId` from repo `AGENTS.md`, and `openQuestions`: single question.
3. Decide from MCP and record:

```md
### Clarification (MCP)

- question:
- branch:
- mcp recommendation:
- decision:
- rationale:
```

If MCP is unavailable, ask user one question and record under `### Clarification (user)`.

---

## Critique

Per `plan.md` and `index.md` when branched:

1. `writing-plans` self-review
2. Approved-spec compliance
3. Global/repo-local `PLANS.md` ExecPlan audit
4. Phase/task sizing for low-model execution
5. **Ambiguity & drift audit per task (implementer POV):** read each task as a fast model would — list every assumption it would have to make; eliminate each. Acceptance concrete and testable; scope bounded; exact files/signatures/data shapes present.
6. Domain-skill review per milestone
7. Reviewer MCP (`workflowStage`: `critique`)

Append Critique Classification to each plan file.

---

## Gate

Per branch `plan.md` and plans `index.md`:

- [ ] Plan exists; `writing-plans` used
- [ ] Clarifications MCP-routed or user fallback documented
- [ ] Matches approved spec branch; no cross-domain scope creep
- [ ] Global/repo-local `PLANS.md` ExecPlan gate clean
- [ ] Milestones phase-sized with files, tests, validation, absence checks
- [ ] Each task self-contained: implementer could execute with zero assumptions (drift audit clean); acceptance concrete & testable; files/signatures/data shapes specified; boundaries set
- [ ] DB changes match the spec's Schema Impact; no new table/model without the spec's documented justification
- [ ] Domain skills assigned or N/A per milestone
- [ ] Reviewer MCP classified; blocking resolved

Fail: `revise plan -> critique -> gate`

Pass: `write outline -> scaffold -> enrich -> validate -> finalize (waiting) -> stop`

---

## Implementation-state memory generation

After creating the implementation plan, create `implementation-outline.yml` in the plan folder.

The outline must include:

- plan id
- plan title
- plan path
- spec path
- worktree (`branch_name`, `worktree_path`) carried from my-spec-designer — omit only if spec-design recorded `worktree: skipped:<reason>`
- model policy
- defaults
- phases
- rough task names per phase

The scaffold copies the `worktree` block into `implementation.memory.yml`, so `my-subagent-engineer` can enforce the branch before pushing.

See [templates/implementation-outline.example.yml](templates/implementation-outline.example.yml).

Do not manually write full phase/task implementation memory.

Run:

```bash
python3 ~/.cursor/skills/my-plan-writer/scripts/scaffold_implementation_state.py \
  <plan-folder>/implementation-outline.yml \
  --out <plan-folder>/implementation-state
```

Use `--force` only to overwrite existing scaffold during planning.

Then enrich the generated phase and task memory files.

For each phase, fill:

- goal
- acceptance criteria
- dependencies

For each task, fill (concrete and self-contained — no vague placeholders):

- goal — the specific behavior, naming exact files / functions / data shapes; not a restatement of the title
- acceptance criteria — concrete and testable (exact assertions or sample input → output); never "works correctly"
- dependencies
- domain
- domain skill, if applicable
- risks — including drift / assumption risks
- test expectations — specific cases, not "add tests"

Then run:

```bash
python3 ~/.cursor/skills/my-plan-writer/scripts/validate_implementation_state.py \
  <plan-folder>/implementation-state
```

If validation fails, update the generated memory files and rerun validation.

Do not dispatch `my-subagent-engineer` until validation passes and user approves the complete plan set.

### Model vs script

| Model writes | Script generates |
|---|---|
| phase/task titles | stable phase/task ids |
| goals, acceptance, dependencies | folder structure |
| domain, domain_skill | default statuses |
| risks, test_expectations | gate profile references |
| gate overrides when required | evidence shells, report placeholders |

Do not copy full gate profiles into task memory:

```yaml
gate_profile: standard-implementation
gate_profile_version: 1
```

### Source of truth

| Stage | Source of truth |
|---|---|
| Before implementation | `plan.md`, `implementation-outline.yml` (can regenerate state) |
| After implementation starts | `implementation-state/` (do not regenerate without migration) |

### Validation failures

- `implementation.memory.yml` missing
- phase or tasks folder missing
- phase goal or acceptance empty
- task goal or acceptance empty
- task missing `gate_profile`
- task missing implementation or code review delegate
- `depends_on` references unknown phase/task (`phase-01`, `task-02`, `phase-01/task-02`)

Does not require implementation evidence yet.

---

## Finalize (waiting)

Run after all branches pass validation. Do not ask for approval yet — record status and stop.

Per branch:

- [ ] `implementation.memory.yml` plan.status = `waiting_for_user_approval`
- [ ] Plan Writer Result appended to `plan.md` (see template below)
- [ ] `user approval: PENDING` recorded

Per plans set (branched):

- [ ] `index.md` written with branch order, dependencies, plan paths, implementation-state paths
- [ ] plans index notes `status: waiting_for_user_approval`

Tell user planning is complete and awaiting approval. **Stop.** Do not dispatch `my-subagent-engineer`.

Status field:

```yaml
# implementation-state/implementation.memory.yml
plan:
  status: waiting_for_user_approval
```

```md
## Plan Writer Result

- wrapped skill used: writing-plans
- layout: single | branched
- plan status: waiting_for_user_approval
- approved spec path(s):
- plan path(s):
- implementation state path(s):
- branch order:
- cross-branch dependencies:
- phase count:
- task count:
- default gate profile:
- gate profile version:
- domain skills assigned:
- implementation delegate:
- code review delegate:
- mcp review status:
- reviewer MCP status:
- memory validation status: passed
- unresolved feedback:
- user approval: PENDING
- next step: awaiting user approval -> my-subagent-engineer
```

---

## User approval

Trigger: user responds after `Finalize (waiting)`.

Present:

- all `plan.md` paths
- all `implementation-state/` paths
- memory validation status
- unresolved non-blocking feedback
- ask: approve handoff to `my-subagent-engineer`?

**Approved:**

- [ ] Update each `implementation.memory.yml`: `plan.status: approved`
- [ ] Proceed to Handoff

**Rejected:**

- [ ] Record feedback in Plan Writer Result
- [ ] `user approval: NO`
- [ ] `revise -> critique -> gate` (or targeted memory enrich if scope unchanged)
- [ ] Rerun validation; return to `Finalize (waiting)`

Do not ask for approval during produce, critique, or memory steps.

---

## Handoff

Only after `user approval: YES`.

- Update Plan Writer Result to approved template (below)
- Dispatch `my-subagent-engineer` with all plan paths and implementation-state paths
- Stop after handoff

```md
## Plan Writer Result (approved)

- wrapped skill used: writing-plans
- layout: single | branched
- plan status: approved
- approved spec path(s):
- plan path(s):
- implementation state path(s):
- branch order:
- cross-branch dependencies:
- phase count:
- task count:
- default gate profile:
- gate profile version:
- domain skills assigned:
- implementation delegate:
- code review delegate:
- mcp review status:
- reviewer MCP status:
- memory validation status: passed
- unresolved feedback:
- user approval: YES
- next step: my-subagent-engineer
```

---

## Anti-patterns

- One ExecPlan for multiple spec branches
- Renaming branch folders differently from spec tree
- Planner questions answered without MCP when MCP is available
- Milestones so large they cannot map to one implementer phase
- Tasks too large for low-model execution
- Missing implementation-state memory
- One-line or vague tasks; acceptance like "works correctly"
- Oversized / entangled tasks the implementer must interpret
- Leaving a decision implicit for the implementer to assume
- Planning a new table/model not justified in the spec's Schema Impact (reuse existing schema by default)
- Manually writing repetitive task/gate YAML instead of using scaffold scripts
- Copying global gate profiles into every task
- Asking for user approval before all plans and memory are complete
- Handing off before memory validation passes
- Dispatching `my-subagent-engineer` while `plan.status` is `waiting_for_user_approval`
- Dispatching `my-subagent-engineer` without `user approval: YES`
- Regenerating implementation-state after implementation starts

---

## Additional resources

- Outline example: [templates/implementation-outline.example.yml](templates/implementation-outline.example.yml)
- Domain skill examples: [../workflow-reference/reference.md](../workflow-reference/reference.md)
