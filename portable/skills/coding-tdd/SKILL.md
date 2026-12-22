---
name: coding-tdd
description: Use when adding behavior or fixing a bug whose cause is known — building a feature test-first, "red/green", "TDD", "write tests for this", or adding tests to existing code. Covers what a good test is, where tests go (seams), the anti-patterns, and the rules of the red → green loop. For a bug whose cause is unknown, start with coding-diagnose-bugs instead; it hands back here for the regression test.
metadata:
  credits: Adapted from Matt Pocock's tdd skill (MIT), https://github.com/mattpocock/skills/tree/main/skills/engineering/tdd
---

# Test-Driven Development

TDD is the red → green loop. This skill is what makes the loop produce tests worth keeping. Every section applies on every cycle: consult them before and during the loop, not after.

## When this skill vs coding-diagnose-bugs

- **Cause known** (you can point at the wrong line, or it's new behavior): this skill, directly.
- **Cause unknown** (something's broken, flaky, or slow and you don't yet know why): coding-diagnose-bugs first. Its Phase 5 comes back here for the regression test.

## What a good test is

Tests verify behavior through public interfaces, not implementation details. Code can change entirely; tests shouldn't. A good test reads like a specification: "user can checkout with valid cart" tells you exactly what capability exists, and it survives refactors because it doesn't care about internal structure.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for when to mock (system boundaries only).

## Seams: where tests go

A **seam** is the public boundary you test at: the interface where you observe behavior without reaching inside. Tests live at seams, never against internals.

**Name the seams before writing any test.** Write down each seam under test with a one-line note on what it catches and what it misses. You can't test everything; naming seams up front puts testing effort on the critical paths and complex logic instead of every edge case.

- In plan mode, the seams go in the plan (frank approves them with it).
- Outside plan mode, state them and proceed.
- **Stop and ask frank only** when the interface itself is in question (where the seam belongs, what it should expose) or several seams are plausible and the choice changes what gets caught.
- **Running unattended** (looper-build-review, a subagent): don't stop. Pick the most plausible seam, note the choice and the alternative in your report, and continue.

## Anti-patterns

- **Implementation-coupled**: mocks internal collaborators, tests private methods, or verifies through a side channel (querying the database instead of using the interface). The tell: the test breaks when you refactor but behavior hasn't changed.
- **Tautological**: the assertion recomputes the expected value the way the code does (`expect(add(a, b)).toBe(a + b)`, a snapshot derived by hand the same way, a constant asserted equal to itself), so it passes by construction and can never disagree with the code. Expected values come from an independent source of truth: a known-good literal, a worked example, the spec.
- **Horizontal slicing**: writing all tests first, then all implementation. Bulk tests verify _imagined_ behavior: they test the _shape_ of things rather than user-facing behavior, go insensitive to real changes, and lock in test structure before you understand the implementation. Work in **vertical slices**: one test → one implementation → repeat, each test a **tracer bullet** that responds to what the last cycle taught you.

## Rules of the loop

1. **Red before green.** Write one failing test, run it, and confirm it fails **for the right reason** (the assertion, not an import error, typo, or missing fixture). Then write only enough code to pass it. Don't anticipate future tests or add speculative features.
2. **One slice at a time.** One seam, one test, one minimal implementation per cycle. Run the full suite at the end of each slice.
3. **Refactoring is not part of the loop.** Once everything is green, refactoring comes from review: apply codereview-overengineering findings or run `/simplify`. Never refactor mid-loop.

## Red flags

- You wrote a second test before the first one went green → horizontal slicing.
- The test passed on its first run → it never was red; check that it can fail.
- The expected value came from running the code or copying its formula → tautological.
- You're mocking a module you wrote → implementation-coupled; test through the caller's interface.
