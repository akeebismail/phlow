# Subagent dispatch contract

Every subagent dispatch requires:

1. Explicit `model` or model tier from routing
2. `Required skills` block at the top of the prompt

Forbidden: generic subagents with no skill instructions; all subagents inheriting the same default model.

## Implementer

```yaml
subagent_type: generalPurpose
model: composer-2.5-fast
description: "Implement task <id>"
```

Prompt header:

```text
Required skills:
/superpowers:test-driven-development for behavior changes
/superpowers:systematic-debugging if tests or runtime fail unexpectedly
/<domain skill>, if required

You are the implementer for exactly one my-subagent-engineer task.
Do not execute other tasks.
Do not perform codebase review.
Use composer-2.5-fast only.
```

## Codebase reviewer

Via `superpowers:requesting-code-review` only:

```yaml
subagent_type: superpowers:requesting-code-review
model_tier: gpt-5.5-high
```

Prompt header:

```text
Required skills:
/superpowers:requesting-code-review
/<domain review skill>, if required

Review exactly one task diff.
Do not implement changes.
Do not use composer-2.5-fast or gpt-5.5-extra-high.
```

## Debugging

```yaml
subagent_type: generalPurpose
model_tier: gpt-5.5-medium
```

Use `high` for architecture, security, data integrity, migration failures.

## Domain execution/review

```text
Required skills:
/<exact domain skill from task memory>
/superpowers:test-driven-development, if behavior changes
/superpowers:requesting-code-review, if review mode
```

## Invalid dispatches

- No `Required skills` block
- Implementer on `gpt-5.5-extra-high`
- Reviewer on `composer-2.5-fast` or `gpt-5.5-extra-high`
- Generic reviewer when `requesting-code-review` is available
- One subagent asked to implement, test, debug, and review together

## Model tiers

| Tier | Resolve to |
|------|------------|
| high | gpt-5.5-high → medium → composer-2.5-fast |
| medium | gpt-5.5-medium → composer-2.5-fast |
| implementer | composer-2.5-fast always |

Never auto-select `extra-high`. Model unavailability never skips a step.
