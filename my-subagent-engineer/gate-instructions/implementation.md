# Gate: implementation

Execute exactly one task scope via the implementation delegate.

## Steps

1. Load task `delegates.implementation` (default `superpowers:subagent-driven-development`).
2. Dispatch implementer with `composer-2.5-fast` and a `Required skills` block — see [reference/subagent-dispatch.md](../reference/subagent-dispatch.md).
3. Provide only this task's scope: goal, acceptance, files, tests, domain skill, prior phase summary if needed.
4. Do **not** include remaining tasks as executable work.
5. If implementer returns ambiguity → run MCP clarification (see `mcp-review.md` clarification section) → resume implementation.
6. If domain skill is required, load and use it during implementation; record evidence.

## MCP clarification (during implementation)

When a decision is not answered by spec/plan:

1. Switch to `medium`.
2. Prep context: question, phase/task id, spec/plan excerpts, options.
3. `submit_critique` → poll `get_critique_result` until `complete` or `failed`.
4. Record decision; continue implementation.
5. If MCP degraded after one poll → record `mcp: degraded` and continue with best safe default.

## Evidence

Write `evidence/<phase>/<task>/implementation.md` with files changed, delegate used, domain evidence, clarification decisions.
