# Gate: task_report

Close out one task and advance task pointer.

## Steps

1. Append task summary to phase `report.md` and master `implementation.report.md` if present.
2. Mark task `status: complete` unless blocked.
3. Run `python3 scripts/update_gate.py --state <dir> --complete --scope task --phase <p> --task <t> --gate task_report`.
4. If more tasks remain in phase → `next_gate.py` returns next task's first gate.
5. If phase tasks complete → phase gate profile takes over.

## Report template

```md
## Task {id}: {title}

- iteration cycles:
- model tiers used:
- BASE_SHA / HEAD_SHA:
- files changed:
- tests / validation:
- domain execution evidence:
- domain review evidence:
- reviewer MCP status:
- code review summary:
- green: YES | NO
- unresolved:
```

## Evidence

Write `evidence/<phase>/<task>/task-report.md` mirroring the report fields.
