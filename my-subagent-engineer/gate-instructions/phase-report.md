# Gate: phase_report

Close phase and advance to next phase automatically.

## Steps

1. Append phase report to master implementation report.
2. Mark phase `status: complete` when green.
3. Update `implementation.memory.yml` current_phase / current_task pointers.
4. **Do not ask** "should I continue?" — start next phase immediately.

## Report template

```md
## Phase {id}: {title}

- tasks completed:
- iteration cycles used (max 4 per task):
- model tiers used:
- BASE_SHA / HEAD_SHA:
- phase tests:
- phase code review:
- phase MCP status:
- green: YES | NO
- unresolved:
```

## Evidence

Update `phases/<phase>/report.md` and `evidence/<phase>/phase-report.md`.
