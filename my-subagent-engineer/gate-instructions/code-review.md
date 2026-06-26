# Gate: code_review

Mandatory codebase review for this task's diff.

## Steps

1. Invoke task `delegates.code_review` (default `superpowers:requesting-code-review`).
2. Dispatch reviewer at `high` tier; `medium` only for low-risk mechanical review.
3. Never use `composer-2.5-fast` or `gpt-5.5-extra-high` for review.
4. Scope to this task's diff; provide `BASE_SHA`, `HEAD_SHA`, plan path, task summary.
5. Record Critical and Important findings in task memory `issues.review_findings`.

## Evidence

Write `evidence/<phase>/<task>/code-review.md` with review summary and finding counts.

## Block

This gate is **never** skippable. Missing preferred model → inline fallback at best available non-extra-high tier.
