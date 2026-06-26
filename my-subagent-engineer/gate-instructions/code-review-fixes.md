# Gate: code_review_fixes

Resolve code review findings before MCP review.

## Steps

1. Fix all Critical findings.
2. Fix Important findings or document user-approved deferral in evidence.
3. Re-run affected tests; capture fresh output.
4. If fixes required another implementation pass, note iteration count (max 4 revise cycles per task).

## Evidence

Write `evidence/<phase>/<task>/code-review-fixes.md`:

```md
- Critical fixed:
- Important fixed:
- Important deferred (with approval):
- re-test output:
```

## Block

Do not proceed to `mcp_review` with unresolved Critical findings.
