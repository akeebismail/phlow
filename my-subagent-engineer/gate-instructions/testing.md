# Gate: tests

Run TDD GREEN and task validation commands.

## Test quality requirements

- no fake tests
- no mock tests
- real integration tests and e2e with seed data
- identify all edge cases and write tests for each cases both negative and positive

## Steps

1. Invoke `superpowers:test-driven-development` to reach GREEN for behavior changes.
2. Confirm every edge case from `tdd-baseline` has **positive and negative** coverage in **real integration or e2e** tests with **seed data** — not fakes or mocks substituting for production behavior.
3. Run task `test_expectations` and plan milestone validation commands.
4. Capture **fresh** command output.
5. On unexpected failure → invoke `superpowers:systematic-debugging` before fixing.

## Evidence

Write `evidence/<phase>/<task>/tests.log` with commands and output.
Write `evidence/<phase>/<task>/testing.md` summarizing:

```md
- edge cases covered (positive / negative):
- integration/e2e tests run:
- seed data used:
- RED/GREEN status:
- validation results:
- fake or mock tests: none (required)
```

## Block

Task cannot pass review gates without fresh test evidence or justified N/A from `tdd_baseline`.
Reject GREEN if tests are fake, mock-only, or omit negative/positive cases for identified edge cases.
