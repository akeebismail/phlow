# Gate: enrich_task

Load task context before any execution.

## Steps

1. Read `implementation.memory.yml`, current phase `phase.memory.yml`, and task `*.memory.yml`.
2. Read approved `plan.md`, spec excerpt, repo `AGENTS.md`, global `../workflow-reference/IMPLEMENT.md`, repo-local overrides.
3. Confirm task `goal`, `acceptance`, `depends_on`, `domain_skill`, delegates, and `gate_profile`.
4. If `goal` or `acceptance` is empty, enrich from plan milestone text and re-validate planning memory.
5. Record `BASE_SHA` on first task of the plan if not already set.

## Evidence

Write `evidence/<phase>/<task>/enrich-task.md`:

```md
- plan path:
- spec path:
- task goal:
- acceptance:
- domain skill:
- BASE_SHA:
- files to inspect / change / not change:
```

## Block

Stop only if plan.status is not `approved` → `my-plan-writer`.
