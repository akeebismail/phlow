# Gate: mcp_review

Independent Reviewer-MCP review of **this task's CODE against its spec and plan**. You are verifying that the implementation correctly and completely implements the task's spec/plan — no drift, no gaps, no unapproved deviations. This is **NOT** a review of evidence files, gates, reports, or whether the test suite is green.

## What to submit (the real code, not a summary)

1. The actual diff for this task: `git diff <BASE_SHA>..HEAD -- <files this task changed>`.
2. The task's spec excerpt + plan acceptance criteria — what the code is supposed to do.
3. The task goal and any clarification decisions made during implementation.

## Steps

1. Build the diff and gather the spec/plan excerpt for this task.
2. `submit_critique(input)` with `workflowStage: review` and `targetPageId` from repo `AGENTS.md`:
   - `spec`: the task's spec/plan excerpt + acceptance
   - include the diff / code under review
   - `objective`: "Verify this implementation matches the spec and plan. Flag drift, missing requirements, incorrect behavior, edge cases not handled, and any deviation from the spec."
3. Poll `get_critique_result({ reviewId })` until `complete` or `failed`:
   - `complete` → use `decision`, `blockingFindings`, `nonBlockingFindings`.
   - `failed`, or still `running` after one poll → record `mcp: degraded` with the `reviewId`/error and continue. Do not loop.
4. Every **blocking** finding (spec/plan drift, gap, wrong behavior) must be fixed before this gate passes. Non-blocking findings carry into `mcp_review_fixes`.

## Evidence

Write `evidence/<phase>/<task>/mcp-review.md`:

```md
- reviewId:
- decision:
- diff reviewed: <BASE..HEAD> + files
- blocking findings (spec/plan drift, gaps) + how fixed:
- non-blocking findings:
```

Record findings in task memory `issues.mcp_findings`. Empty findings is valid only with a real `decision: approved` from the MCP — never as a default.
