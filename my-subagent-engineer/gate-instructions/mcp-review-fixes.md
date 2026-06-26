# Gate: mcp_review_fixes

Resolve blocking MCP findings.

## Steps

1. Address unresolved blocking items from MCP critique.
2. Re-run validation affected by fixes.
3. Re-run domain review if domain invariants may have regressed.
4. If iteration would exceed 4 cycles, mark task blocked and escalate per skill hard-stop rules.

## Evidence

Write `evidence/<phase>/<task>/mcp-review-fixes.md` with resolved items and re-test output.
