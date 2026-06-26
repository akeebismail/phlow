# Gate: self_review_fixes

Resolve issues found during `self_review` before running tests.

## Steps

1. Fix every issue raised in `self_review` evidence (correctness, scope, spec/plan compliance, obvious smells).
2. If a finding is intentionally not fixed, record why in evidence.
3. Keep changes within this task's scope; do not start unrelated work.
4. If fixes required a meaningful re-implementation, note the iteration count (max 4 revise cycles per task).

## Evidence

Write `evidence/<phase>/<task>/self-review-fixes.md`:

```md
- self_review findings fixed:
- findings deferred (with reason):
- scope kept to task: yes/no
- iteration:
```

## Block

Do not proceed to `tests_after_implementation` with unresolved self-review correctness issues.
