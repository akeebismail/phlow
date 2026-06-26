# Gate: tdd_baseline

Establish RED baseline before implementation for behavior changes.

## Test quality requirements

- no fake tests
- no mock tests
- real integration tests and e2e with seed data
- identify all edge cases and write tests for each cases both negative and positive

## Steps

1. Invoke `superpowers:test-driven-development` for this task when behavior changes.
2. Enumerate edge cases from acceptance criteria, spec, and failure modes — cover **positive and negative** cases for each.
3. Write or identify **failing** tests that encode those cases using **real integration or e2e** paths and **seed data** — not stubs, fakes, or mocks standing in for the system under test.
4. Capture RED output before implementation starts.
5. If no behavior change (docs-only, config-only with no runtime effect), record justified N/A with reason.

## Evidence

Write `evidence/<phase>/<task>/tdd-baseline.md`:

```md
- behavior change: yes | no
- edge cases identified:
- positive cases:
- negative cases:
- integration/e2e approach:
- seed data used:
- RED command:
- RED output excerpt:
- N/A reason (if applicable):
```

## Block

Do not proceed to `implementation` without RED evidence or documented N/A.
Do not proceed with fake tests, mock-only tests, or missing negative/positive coverage for identified edge cases.
