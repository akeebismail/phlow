# Gate: migration_safety_review

Optional task gate for migration / data-integrity risk. Usually added via `gate_overrides.add_after.implementation`.

## Steps

1. Review migration for forward/backward compatibility.
2. Verify rollback path and data integrity constraints.
3. Confirm validation covers failed/pending/completed states when applicable.

## Evidence

Write `evidence/<phase>/<task>/migration-safety-review.md`.

## Block

Required when `risk_flags` includes `migration` or `data_integrity` unless explicitly skipped with reason.
