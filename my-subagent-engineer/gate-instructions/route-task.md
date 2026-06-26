# Gate: route_task

Resolve models, delegates, and overrides before work begins.

## Steps

1. Run `python3 scripts/resolve_gate_profile.py --state <state-dir> --scope task --phase <phase> --task <task>`.
2. Confirm effective gate list matches expectations; note any `gate_overrides`.
3. If `gate_overrides.skip` is non-empty, verify each skipped gate has a `reason` entry.
4. Select implementer model: `composer-2.5-fast` unless task `model_policy` requires otherwise.
5. Select review tier: `high` by default; `medium` only for low-risk mechanical review.

## Skill routing

| Activity | Skill / tier |
|----------|----------------|
| Implementation | task `delegates.implementation`, `composer-2.5-fast` |
| TDD | `superpowers:test-driven-development` |
| Debugging | `superpowers:systematic-debugging`, `medium` or `high` |
| Code review | task `delegates.code_review`, `high` default |
| Domain work | task `domain_skill` when set |

Model unavailability is never a skip reason — fall back inline and record `dispatch: inline-fallback`.

## Evidence

Write `evidence/<phase>/<task>/route-task.md` with resolved profile, effective gates, models, and delegates.
