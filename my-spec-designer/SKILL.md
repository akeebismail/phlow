---
name: my-spec-designer
description: Use before implementation planning for substantial coding tasks, architecture changes, multi-file changes, or unclear feature requests. Wraps superpowers:brainstorming with MCP-routed clarifications, then creates/uses a git worktree (superpowers:using-git-worktrees) on a topic branch before designing so parallel sections never collide. Branched specs per domain subfolder, domain-skill routing, sharpens the domain model (CONTEXT.md glossary + docs/adr ADRs via grill-with-docs), investigates the existing DB schema and prefers reuse before designing new tables/models, critique/revise gates, reviewer MCP, explicit user approval; carries the branch name through plan-writer and subagent-engineer to PR. Not for trivial single-file mechanical edits.
---

# My Spec Designer

**Announce at start:** "I'm using the my-spec-designer skill."

Wraps: `superpowers:brainstorming`, `superpowers:using-git-worktrees`, `grill-with-docs` (domain model: CONTEXT.md + ADRs)

Do not replace `brainstorming`. Invoke it where supported. If skill invocation is unavailable, follow the installed `brainstorming` instructions manually.

**Overrides when this skill is active:**

- Before writing any spec files, ensure a git worktree exists for the topic branch (see **Worktree setup**). All design, planning, and implementation happen inside that worktree.
- Specs must be **detailed, explicit, and self-contained** (see **Specification depth & precision**) — an implementer, including a fast model, must build from them with zero assumptions and no drift.
- Do not invoke `writing-plans` or any implementation skill. After finalize and user approval, the next step is `my-plan-writer` only.
- Do not answer `brainstorming` clarifying questions from guesswork. Route every clarifying question to Reviewer MCP first. Ask the user only if MCP is unavailable or explicitly returns `needs_human`.
- Do not write one monolithic spec when the work must be designed in phases or branches; use the branched layout below.
- Read global `../workflow-reference/PLANS.md`, then current repo `AGENTS.md`, repo-local `PLANS.md` overrides when present, and feature docs.

---

## Top-level flow

```dot
digraph spec_top {
    rankdir=TB;

    "Prep" [shape=box];
    "Brainstorm: determine topic + branch name" [shape=box];
    "Ensure worktree (using-git-worktrees)" [shape=box];
    "Single scope or branches?" [shape=diamond];
    "Produce single spec" [shape=box];
    "For each branch: produce spec" [shape=box];
    "Critique + gate" [shape=box];
    "Write index.md" [shape=box];
    "Finalize + user approval" [shape=box];
    "Stop" [shape=box];

    "Prep" -> "Brainstorm: determine topic + branch name";
    "Brainstorm: determine topic + branch name" -> "Ensure worktree (using-git-worktrees)";
    "Ensure worktree (using-git-worktrees)" -> "Single scope or branches?";
    "Single scope or branches?" -> "Produce single spec" [label="single"];
    "Single scope or branches?" -> "For each branch: produce spec" [label="branches"];
    "Produce single spec" -> "Critique + gate";
    "For each branch: produce spec" -> "Critique + gate";
    "Critique + gate" -> "Write index.md" [label="branched only"];
    "Critique + gate" -> "Finalize + user approval" [label="single"];
    "Write index.md" -> "Finalize + user approval";
    "Finalize + user approval" -> "Stop";
}
```

Produce = `brainstorming` dialogue (with MCP-routed questions) + domain skills + written spec file(s).

End-to-end pipeline (the branch created here is the canonical branch for all of it):

```text
my-spec-designer: brainstorm -> determine topic + branch -> ensure worktree -> design specs
  -> my-plan-writer (in worktree)
  -> my-subagent-engineer (in worktree)
  -> finishing-a-development-branch: commit + push BRANCH_NAME -> open PR
```

---

## Worktree setup

`brainstorming` and all downstream work must run inside a dedicated git worktree so parallel design sections never collide on the main checkout. Wrap `superpowers:using-git-worktrees`.

Sequence:

1. Run `brainstorming` only far enough to settle the **topic** and a **branch name**.
   - Branch name derives from the topic: `feat/<topic-slug>`, unless repo `AGENTS.md` / `PLANS.md` defines another convention.
   - Reuse the same `<topic>` slug as the spec folder `docs/superpowers/specs/YYYY-MM-DD-<topic>/`.
2. **Ensure the worktree exists for that branch — project-local, INSIDE the repo.** The worktree MUST live at `<repo-root>/.worktrees/<branch-slug>`. Never the global `~/.config/superpowers/worktrees/...` location and never a sibling directory outside the workspace.

   `using-git-worktrees` only auto-selects `.worktrees/` when that directory **already exists and is git-ignored**; otherwise it prompts and, unattended, falls back to the global location outside the repo. So make `.worktrees/` selectable first:

   ```bash
   cd "$(git rev-parse --show-toplevel)"             # main repo root
   grep -qxF '.worktrees/' .gitignore 2>/dev/null || echo '.worktrees/' >> .gitignore
   mkdir -p .worktrees                               # create BEFORE the check: `git check-ignore .worktrees` only passes once the dir exists
   git check-ignore -q .worktrees || echo "WARNING: .worktrees not git-ignored — fix .gitignore before continuing"
   ```

   Then create/reuse the worktree under it:

   ```bash
   git worktree add .worktrees/<branch-slug> -b <branch-name>   # reuse existing if present
   ```

   You may invoke `superpowers:using-git-worktrees` instead — it will now pick `.worktrees/` because it exists and is ignored. Either way, **verify** with `git worktree list` that the path is under `<repo-root>/.worktrees/` before writing any files.
3. Record `BRANCH_NAME` and `WORKTREE_PATH` (must be under `<repo-root>/.worktrees/`). **Every** subsequent file write — spec `design.md`, `index.md`, and everything `my-plan-writer` / `my-subagent-engineer` produce — happens inside `WORKTREE_PATH`.

If worktree creation is genuinely unavailable (no git repo, or `using-git-worktrees` cannot run), record `worktree: skipped:<reason>`, warn the user that parallel sections may collide, and continue on the current branch.

`BRANCH_NAME` is the canonical branch for the whole pipeline: `my-subagent-engineer` → `finishing-a-development-branch` commits and pushes to `BRANCH_NAME` and opens the PR. Carry `BRANCH_NAME` + `WORKTREE_PATH` through every handoff.

---

## Branched specs

Branch when any of:

- input notes describe multiple subsystems/domains
- `brainstorming` scope check says decompose
- ownership boundaries differ per subsystem
- phased delivery is required and phases are independently spec-able

Layout:

```text
docs/superpowers/specs/YYYY-MM-DD-<topic>/
  index.md
  <core-domain-name>/
    design.md
```

For each branch, complete `produce -> critique -> gate -> [revise -> critique -> gate]*` before starting the next branch unless the user approves parallel drafts.

Index must include:

- branch table: domain folder, path, green YES/NO, depends on
- cross-cutting constraints
- implementation order recommendation for `my-plan-writer`
- links to each branch `design.md`

Single-scope work may use:

`docs/superpowers/specs/YYYY-MM-DD-<topic>-design.md`

---

## Brainstorming clarifications -> Reviewer MCP

`brainstorming` asks questions one at a time. For each question:

1. Do not invent the answer or ask the user first unless MCP is unavailable.
2. Prep context:
   - question verbatim
   - source skill: `brainstorming`
   - what is already known from notes, repo, and prior decisions
   - options under consideration, if any
   - branch/domain affected
3. Call Reviewer MCP clarification (`critique_plan`, `workflowStage`: `prep`).
4. Record decision and continue `brainstorming` with that answer.

Record:

```md
### Clarification (MCP)

- question:
- source skill: brainstorming
- branch:
- mcp recommendation:
- decision:
- rationale:
```

If MCP is unavailable or skipped, ask the user one question and record under `### Clarification (user)`.

---

## Domain skill routing

Apply per branch or single spec. Add to each `design.md`:

```md
## Domain Skill Decision

- domain-specific work: YES/NO
- required domain skill:
- reason:
- used:
- evidence:
```

Examples: [../workflow-reference/reference.md](../workflow-reference/reference.md).

---

## Domain model (CONTEXT.md + ADRs)

Spec design actively **sharpens the project's domain model** — not just the spec files. Wrap `grill-with-docs` for the interactive pass; the rules below govern regardless of whether the skill loads.

### Files — create lazily (only when there is something to write)

- `CONTEXT.md` (repo root) — the ubiquitous-language **glossary** for the context. If `CONTEXT-MAP.md` exists at the root, the repo has multiple contexts; the map points to per-context files (e.g. `src/<context>/CONTEXT.md`) — update the one for the domain you are designing.
- `docs/adr/NNNN-slug.md` — Architecture Decision Records, sequentially numbered (system-wide at root `docs/adr/`, or per-context `src/<context>/docs/adr/`).
- Formats: [../grill-with-docs/CONTEXT-FORMAT.md](../grill-with-docs/CONTEXT-FORMAT.md), [../grill-with-docs/ADR-FORMAT.md](../grill-with-docs/ADR-FORMAT.md).

### During Produce / Critique — apply while writing each spec

- **Challenge against the glossary** — a term that conflicts with `CONTEXT.md` → call it out and resolve it before writing it into the spec.
- **Sharpen fuzzy language** — overloaded terms ("account" = Customer or User?) → propose one precise canonical term.
- **Concrete scenarios** — stress-test domain relationships with edge-case scenarios to force precise boundaries.
- **Cross-reference code** — if a stated behavior contradicts the code, surface the contradiction.
- **Update `CONTEXT.md` inline** — resolve a term → write it immediately, do not batch. `CONTEXT.md` is a glossary **only**: no implementation details, no spec content, no decisions.

### ADRs — offer sparingly

Create an ADR only when **all three** hold: (1) hard to reverse, (2) surprising without context, (3) a real trade-off with genuine alternatives. If any is missing, skip it.

Get the next sequential number/path with the helper (it handles numbering only — you write the ADR content per `ADR-FORMAT.md`):

```bash
python3 ~/.agents/skills/my-spec-designer/scripts/next_adr.py --dir <docs/adr> --title "<decision title>"
```

### Evidence

Record in each `design.md`:

```md
## Domain Model Evidence
- context file (CONTEXT.md path):
- glossary terms added / sharpened:
- ADRs created (path + title):
- conflicts found vs glossary or code:
```

---

## Data model & schema reuse

Before specifying **any** new table or model, investigate the existing database first and prefer reuse/extension over new structures.

### Investigate first

1. Locate schema sources in the repo: migrations (`migrations/`, `alembic/`, `prisma/schema.prisma`, etc.), ORM models/entities, `schema.sql` / DDL dumps, and the data terms already in `CONTEXT.md`.
2. If a live database or introspection is available (credentials present), inspect the **actual** tables, columns, types, indexes, constraints, and relationships — do not trust stale migrations alone.
3. Map the existing tables/columns relevant to this feature, including naming conventions and keys, and how the domain concepts (CONTEXT.md) map onto them.

### Decide reuse vs new

- Default to **extending or reusing** an existing table/model.
- Propose a **new** table/model only when reuse is genuinely wrong — different lifecycle, ownership boundary, cardinality, or it would overload an existing concept. Record the rejected reuse option and why.
- A new table that duplicates a concept already in the schema is an anti-pattern — sharpen the term in `CONTEXT.md` and extend the existing data instead of forking it.

### Record in each design.md

```md
## Schema Impact
- existing tables/models reviewed:
- source inspected: migrations | ORM models | live DB introspection
- reuse / extend decision:
- new tables/models (with justification + rejected reuse):
- migrations / backfills required:
- constraints, indexes, relationships affected:
```

---

## Prep

- [ ] Read repo `AGENTS.md` including `targetPageId`
- [ ] Read global `../workflow-reference/PLANS.md`
- [ ] Read repo-local `PLANS.md` overrides if present
- [ ] Read user notes / system specs; flag multi-domain or phased scope
- [ ] Read relevant architecture / feature docs
- [ ] Read `CONTEXT.md` (or `CONTEXT-MAP.md` → the per-context `CONTEXT.md`) and scan `docs/adr/` for the domain being designed
- [ ] Locate DB schema sources (migrations, ORM models, schema dumps); note whether live-DB introspection is available
- [ ] Decide single spec vs branched layout
- [ ] Invoke `brainstorming`; settle topic + `BRANCH_NAME`
- [ ] Ensure **project-local** worktree at `<repo-root>/.worktrees/<branch>` — gitignore `.worktrees/` first so it is selected over the global/outside location; verify `git worktree list`; record `WORKTREE_PATH`
- [ ] Record spec root path (inside `WORKTREE_PATH`)

---

## Specification depth & precision

Specs exist so the implementer — often a fast/low-tier model — builds the right thing without guessing. A narrow, vague, or one-blob spec causes wrong assumptions and drift. Every spec must be **detailed, explicit, and self-contained**.

### Rules

- **Explain, don't gesture.** Write the reasoning and the full behavior in prose, not just terse bullets. State the *why* and the complete *what*.
- **Fully specify every behavior:** exact inputs, outputs, data shapes/types, ordering, error handling, and edge cases — each with at least one **worked example** (Given/When/Then, or sample input → output).
- **Anchor to the codebase:** exact file paths, module/function/type names, and signatures where known; before/after for changes.
- **Mark boundaries:** what must NOT change, what is out of scope, what is intentionally deferred.
- **No vague verbs.** "handle", "support", "manage", "improve", "robust", "properly", "etc." are banned unless immediately made concrete.
- **No-assumptions rule:** if an implementer would have to assume anything to proceed, the spec is incomplete — resolve it (MCP/user) or state the decision explicitly.

### Detailed, not complex

Detail ≠ complexity. Do not write one dense, entangled blob. Decompose into **small, clearly-bounded behaviors**, each simple and fully specified. The implementer should face many simple, unambiguous pieces — never one complex one it must interpret.

---

## Produce

Using `brainstorming`, produce spec content.

- Route every clarifying question through MCP.
- Apply domain skills for domain-specific sections before writing them.
- Write to the correct path.

Each spec must include:

- [ ] Problem / business impact
- [ ] Goals / non-goals
- [ ] Ownership boundary
- [ ] Affected layers
- [ ] Proposed behavior
- [ ] Canonical runtime path
- [ ] Replaced behavior, if any
- [ ] Required deletions
- [ ] Illegal patterns
- [ ] Edge cases
- [ ] Worked examples / acceptance scenarios per behavior (Given/When/Then or sample input → output)
- [ ] Explicit data shapes/types and error & edge handling
- [ ] Exact file paths / function signatures where known; "do not change" boundaries
- [ ] Test strategy
- [ ] Absence checks
- [ ] Domain Skill Decision
- [ ] Domain Model Evidence (CONTEXT.md updates + ADRs)
- [ ] Schema Impact (existing schema reviewed; reuse-vs-new decision)
- [ ] Reviewer MCP status
- [ ] Clarification log

---

## Critique

Run per spec file, then critique `index.md` when branched:

1. `brainstorming` self-review
2. repo-guidance review (`AGENTS.md` + global/repo-local `PLANS.md` design gate)
3. domain-skill review if required
4. domain-model check (`grill-with-docs`): glossary conflicts resolved, `CONTEXT.md` updated inline, ADRs offered for hard-to-reverse trade-offs
5. **Ambiguity & drift audit (implementer POV):** re-read each spec as the implementer would — assume a fast model — and list every place it could be misread or needs an assumption. Eliminate each (add detail, examples, boundaries) before gate.
6. Reviewer MCP critique (`workflowStage`: `critique`)

Append Critique Classification to the spec.

---

## Reviewer MCP

Read tool schema before calling `critique_plan`.

Read `targetPageId` from repo `AGENTS.md`. Missing/placeholder -> `skipped:missing-targetPageId`.

### Call shape (submit/poll; avoid blocking)

`critique_plan` is now a bounded convenience wrapper, not a single long blocking call. For any non-trivial clarification/critique, prefer the non-blocking flow and ALWAYS check `status` before reading `decision`:

1. `submit_critique(input)` -> `{ reviewId, status }` (returns immediately).
2. Poll `get_critique_result({ reviewId })` until `status` is `complete` or `failed`:
   - `complete` -> use `decision`, `summary`, `blockingFindings`, `nonBlockingFindings`, `rawMarkdown`.
   - `failed` -> read `error`; treat as degraded -> user fallback (same as `skipped:*`).
3. If you call `critique_plan` directly and it returns `status: "running"` (blocking budget elapsed), take its `reviewId` and poll `get_critique_result` — do NOT treat a pending result as "no decision".

`input` is the same shape for `submit_critique` and `critique_plan`. The legacy assumption that `critique_plan` always returns a `decision` no longer holds.

### Clarification

Use for brainstorming questions and unresolved design choices:

- `workflowStage`: `prep`
- `objective`: `Resolve spec-design clarification`
- `openQuestions`: the single question
- `spec`: notes + spec draft so far
- `implementationPlan`: `Spec-design; no ExecPlan yet`
- `context`: repo constraints, branch id, prior clarification decisions

### Critique

- `workflowStage`: `critique`
- `spec`: full current `design.md` or single spec
- `implementationPlan`: `Spec-design phase. Next: my-plan-writer after approval.`
- `selfReview`: critique steps + classification draft
- `gateCriteria`: Gate checklist
- `openQuestions`: unresolved section

Revise and re-critique on blocking feedback.

---

## Gate

Pass per spec file and for `index.md` when branched:

- [ ] Spec file(s) exist
- [ ] `brainstorming` used; clarifications routed through MCP or user fallback documented
- [ ] Branches used when scope requires split
- [ ] Required domain skill used or N/A with reason
- [ ] No unresolved blocking ambiguity
- [ ] Detailed & self-contained: an implementer could build with zero assumptions (drift audit clean); worked examples, data shapes, and error handling present; no banned vague verbs
- [ ] No hidden fallback / dual path
- [ ] Existing DB schema investigated; any new table/model justified against reuse (Schema Impact recorded)
- [ ] global/repo-local `PLANS.md` design gate clean
- [ ] Reviewer MCP feedback classified
- [ ] Blocking feedback resolved or rejected with reason
- [ ] User explicitly approved spec set

Fail: `revise -> critique -> gate`

Pass: `finalize -> request user approval`

---

## Finalize

Add to each approved spec and index:

```md
## Spec Designer Result

- wrapped skill used: brainstorming, using-git-worktrees, grill-with-docs
- layout: single | branched
- branch name:
- worktree path:
- spec path(s):
- domain skill(s):
- context file(s) updated (CONTEXT.md):
- ADRs created (docs/adr/):
- reviewer MCP status:
- unresolved feedback:
- user approval: YES/NO
- next step: my-plan-writer
```

Hand off all approved paths **plus `BRANCH_NAME` and `WORKTREE_PATH`** to `my-plan-writer`, so planning and implementation run in the same worktree and `finishing-a-development-branch` later pushes `BRANCH_NAME` and opens the PR.

---

## Anti-patterns

- Answering brainstorming questions without MCP when MCP is available
- Vague verbs (handle / support / improve / robust / "properly") without concrete behavior
- Missing worked examples, data shapes, or error/edge handling
- One dense, complex blob instead of small clearly-bounded behaviors
- Leaving a decision implicit for the implementer to assume
- Putting implementation details, spec content, or decisions in `CONTEXT.md` (it is a glossary only)
- Batching glossary updates instead of writing them inline as terms resolve
- Creating ADRs for easily-reversible or unsurprising decisions
- Designing a new table/model without first investigating the existing schema
- Creating a new table that duplicates an existing concept instead of extending it
- Writing spec/plan/implementation files on the main checkout instead of the topic worktree
- Determining a topic but skipping worktree creation (parallel sections then collide)
- Creating the worktree outside the repo (global `~/.config/...` or a sibling dir) instead of project-local `.worktrees/`
- Handing off to `my-plan-writer` without `BRANCH_NAME` + `WORKTREE_PATH`
- One spec file mixing unrelated domains without an index
- Starting `my-plan-writer` before branch specs and index are approved
