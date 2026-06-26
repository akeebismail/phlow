# Gate: phase_tests

Integration validation after all tasks in a phase complete.

## Steps

1. Run phase-level validation commands from plan milestone.
2. Run integration tests spanning tasks in this phase when defined.
3. Capture fresh output.

## Evidence

Write `evidence/<phase>/phase-tests.log`.
