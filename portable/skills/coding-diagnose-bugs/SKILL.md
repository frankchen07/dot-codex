---
name: coding-diagnose-bugs
description: Use when something is broken, throwing, failing, flaky, or slow and the cause is not yet known — "debug this", "diagnose", "why is X happening", a bug report, a performance regression, or a fix that didn't work. A diagnosis loop - build a feedback loop that goes red on this bug, minimise, hypothesise, instrument, fix with a regression test, clean up. For a bug whose cause is already known, go straight to coding-tdd.
metadata:
  credits: Adapted from Matt Pocock's diagnosing-bugs skill (MIT), https://github.com/mattpocock/skills/tree/main/skills/engineering/diagnosing-bugs
---

# Diagnosing Bugs

A discipline for bugs whose cause you don't know yet. Skip phases only when explicitly justified, and say which one and why.

**Cause already known?** (you can point at the wrong line) → skip this skill and use coding-tdd: failing test, fix, green. Phase 1's loop may turn out to be exactly that failing test, which is fine: build it, then move on.

## Redact

This skill has you show commands, outputs and captured artifacts. **Redact every secret first**: write `<REDACTED>` in its place. Build loops against env vars so the credential stays in the environment rather than in what you show. Captured artifacts carry auth headers: quote only the lines that carry the signal.

If the redacted output is not enough to diagnose the bug, say so and ask frank.

## Phase 1: Build a feedback loop

**This is the skill.** Everything else is mechanical. If you have a **tight** pass/fail signal for the bug (one that goes red on _this_ bug), you will find the cause; bisection, hypothesis-testing, and instrumentation all just consume it. Without one, no amount of staring at code will save you.

Spend disproportionate effort here. **Be aggressive. Be creative. Refuse to give up.**

### Ways to construct one, in roughly this order

1. **Failing test** at whatever seam reaches the bug: unit, integration, e2e.
2. **Curl / HTTP script** against a running dev server.
3. **CLI invocation** with a fixture input, diffing stdout against a known-good snapshot.
4. **Headless browser script** (Playwright / Puppeteer) that drives the UI and asserts on DOM/console/network.
5. **Replay a captured trace.** Save a real network request / payload / event log to disk; replay it through the code path in isolation.
6. **Throwaway harness.** Spin up a minimal subset of the system (one service, mocked deps) that exercises the bug code path with a single function call.
7. **Property / fuzz loop.** If the bug is "sometimes wrong output", run 1000 random inputs and look for the failure mode.
8. **Bisection harness.** If the bug appeared between two known states (commit, dataset, version), automate "boot at state X, check, repeat" so you can `git bisect run` it.
9. **Differential loop.** Run the same input through old-version vs new-version (or two configs) and diff outputs.
10. **HITL bash script.** Last resort. If a human must click, drive _them_ with [scripts/hitl-loop.template.sh](scripts/hitl-loop.template.sh) so the loop is still structured. Captured output feeds back to you.

### Tighten the loop

Treat the loop as a product. Once you have _a_ loop, **tighten** it:

- Faster? (Cache setup, skip unrelated init, narrow the test scope.)
- Sharper signal? (Assert on the specific symptom, not "didn't crash".)
- More deterministic? (Pin time, seed RNG, isolate filesystem, freeze network.)

A 30-second flaky loop is barely better than no loop; a 2-second deterministic one is a debugging superpower.

### Non-deterministic bugs

The goal is not a clean repro but a **higher reproduction rate**. Loop the trigger 100×, parallelise, add stress, narrow timing windows, inject sleeps. A 50%-flake bug is debuggable; 1% is not, so keep raising the rate until it is.

### When you genuinely cannot build a loop

Stop and say so explicitly. List what you tried. Ask frank for: (a) access to whatever environment reproduces it, (b) a redacted captured artifact (HAR file, log dump, core dump, screen recording with timestamps), or (c) permission to add temporary production instrumentation. Do **not** proceed to hypothesise without a loop.

### Completion criterion: a tight loop that goes red

Phase 1 is done when you can name **one command** (a script path, a test invocation, a curl) that you have **already run at least once** (show the invocation and its redacted output), and that is:

- [ ] **Red-capable**: it drives the actual bug code path and asserts the **reported symptom**, so it goes red on this bug and green once fixed. Not "runs without erroring".
- [ ] **Deterministic**: same verdict every run (flaky bugs: a pinned, high reproduction rate).
- [ ] **Fast**: seconds, not minutes.
- [ ] **Agent-runnable**: you can run it unattended; a human in the loop only via the HITL script.

If you catch yourself reading code to build a theory before this command exists, **stop: jumping straight to a hypothesis is the exact failure this skill prevents.** No red-capable command, no Phase 2.

## Phase 2: Reproduce + minimise

Run the loop. Watch it go red. Confirm:

- [ ] It produces the failure **frank or the reporter** described, not a different failure nearby. Wrong bug = wrong fix.
- [ ] It reproduces across multiple runs (or at a high enough rate to debug against).
- [ ] You captured the exact symptom (error message, wrong output, slow timing) so later phases can verify the fix addresses it.

### Minimise

Shrink the repro to the **smallest scenario that still goes red**. Cut inputs, callers, config, data, and steps **one at a time**, re-running the loop after each cut, and keep only what's load-bearing.

A minimal repro shrinks the hypothesis space in Phase 3 and becomes the clean regression test in Phase 5. Done when **every remaining element is load-bearing**: removing any one makes the loop go green.

## Phase 3: Hypothesise

Generate **3–5 ranked hypotheses** before testing any of them. A single hypothesis anchors on the first plausible idea. When ranking, check what changed since the last known-good state (`git log`, the diff, recent deploys or dependency bumps): recent change near the failing path ranks high.

Each must be **falsifiable**: state the prediction it makes.

> Format: "If <X> is the cause, then <changing Y> will make the bug disappear / <changing Z> will make it worse."

If you can't state the prediction, it's a vibe: discard or sharpen it.

**Print the ranked list, then keep going.** frank often has context that re-ranks instantly ("we just deployed a change to #3") and can interject. Never end your turn just to wait for his ranking.

## Phase 4: Instrument

Each probe maps to a specific prediction from Phase 3. **Change one variable at a time.**

1. **Debugger / REPL inspection** if the environment supports it. One breakpoint beats ten logs.
2. **Targeted logs** at the boundaries that distinguish hypotheses.
3. Never "log everything and grep".

**Tag every debug log** with a unique prefix, e.g. `[DEBUG-a4f2]`. These are temporary and exempt from coding-native-code's "no logging the file doesn't have" rule, on one condition: every one is gone by Phase 6. Cleanup becomes a single grep.

**Perf branch.** For performance regressions, logs are usually wrong. Establish a baseline measurement (timing harness, `performance.now()`, profiler, query plan), then bisect. Measure first, fix second.

## Phase 5: Fix + regression test

Write the regression test **before the fix**, following coding-tdd, but only at a **correct seam**: one where the test exercises the **real bug pattern** as it occurs at the call site. If the only available seam is too shallow (single-caller test when the bug needs multiple callers, a unit test that can't replicate the triggering chain), a test there gives false confidence.

**If no correct seam exists, that itself is the finding.** The architecture is preventing the bug from being locked down. Still apply the fix, prove it with the Phase 1 loop, and say in the report that no regression test guards it and why.

If a correct seam exists:

1. Turn the minimised repro into a failing test at that seam.
2. Watch it fail. If you forced the red by mutating code or a fixture, `diff` against a pristine copy to prove the mutation landed before you trust it.
3. Apply the fix: root cause, within scope (coding-scope-discipline).
4. Watch it pass.
5. Re-run the Phase 1 loop against the original (un-minimised) scenario.

## Phase 6: Cleanup

Required before declaring done (then output-prove-it):

- [ ] Original repro no longer reproduces (re-run the Phase 1 loop)
- [ ] Regression test passes (or the missing seam is documented)
- [ ] All `[DEBUG-...]` instrumentation removed (`grep` the prefix)
- [ ] Throwaway harnesses deleted, including any outside the repo (e.g. in `/tmp`), or moved to a clearly marked debug location you name in the report
- [ ] The confirmed hypothesis is stated in the report, and in the commit/PR message if frank approves a commit, so the next debugger learns
