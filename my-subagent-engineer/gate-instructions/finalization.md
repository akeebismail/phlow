# Gate: finalization_report

Final orchestrator output when `may_stop: true`.

## Steps

1. Write master `implementation.report.md` final section.
2. Set `finalization.status: complete` in implementation memory.
3. Emit final result block.

## Final output template

```md
## Subagent Engineer Result

- phases completed:
- phases green:
- master report path:
- reviewer MCP:
- unresolved:
- branch:
- PR:
- safe to stop: YES
```

## Evidence

Write `evidence/finalization/finalization.md`.
