# Native test coverage for Avin

**Proposal.** Start with an opt-in, unoptimized coverage build that reports which functions, statements and simple branch outcomes the tests exercised. The hardest part is keeping those measurements tied to the source the programmer wrote as the compiler transforms it.

## What SIFT can measure today

Avin 0.0.54 runs SIFT's tests through `avin test`. Its CLI provides no native coverage report. The [SIFT probe](tools/branch_probe.py) instruments a temporary copy of the source and calls the same test functions from a generated program.

In the 204-test run, the probe observed **298 of 300 sampled outcomes (99.3%)**. It counts true and false outcomes for selected single-line `if` statements. It skips pattern bindings, match arms, inline expressions, multiline conditions and individual short-circuit operands. That percentage applies only to the sample.

The two missed outcomes illustrate why a report needs source locations.

- In [parser.avin](sift/parser.avin), the quoted-string reader checks for a missing opening quote. Its callers already check for that quote.
- In [sift.avin](sift/sift.avin), the real-number reader checks whether a successfully parsed value is finite. Avin 0.0.54 already rejects non-finite results, as documented in [findings.md](findings.md).

The probe also exposed missing tests for multiline record limits. Those tests found that the reader could retain fragments after rejecting an oversized record. A coverage report should help developers distinguish such gaps from defensive checks.

## Proposed CLI

Only the first command belongs in the initial release. All four are proposed interfaces.

```sh
avin test --coverage -O0
avin test --coverage --html
avin test --coverage --lcov
avin test --coverage --fail-under 90
```

Default coverage builds to `-O0` and reject an explicit `-O2` until optimized coverage is supported. Begin with terminal summaries by file, module and package, followed by uncovered source locations. Later, add annotated HTML, LCOV for CI and a minimum statement coverage threshold. A failed test must still fail the command regardless of coverage.

## What to count

| Measure | Counting rule | Estimated difficulty |
|---|---|---|
| Function | Mark each source function, method or closure when entered. | Low for named functions, higher for closures |
| Statement | Mark an executable statement when evaluation begins, even if it returns early or traps. | Moderate |
| Line | Group statements by starting line. Mark a line partial when only some statements ran. | Moderate |
| Simple branch | Count true and false separately, including the false path of an `if` without an `else`. | Moderate to high |
| Pattern match | Count each source arm when selected. Track guard outcomes separately. | High |
| Short-circuit expression | Distinguish a skipped operand from an evaluated operand that returned false. | High |
| Optimized build | Preserve source attribution through inlining, elimination and code motion. | Very high |

For example, testing `if ready && valid() then save()` with `ready` false and with both conditions true covers both outcomes of the outer decision. It never exercises a failing `valid()`. The first release should report decision coverage and label operand coverage as unavailable.

## Implementation stages

### 1. Establish the source inventory

Assign each coverage point an ID, package-relative file, source span, kind and enclosing declaration in typed high-level intermediate representation (HIR), before generic specialization. Build this inventory independently of execution so uncalled functions appear with zero hits. Include application and library source in the package under test. Exclude test code, dependencies, runtime helpers and generated glue by default. Report unsupported constructs separately.

Generic instances share their source declaration's IDs. Give each closure its own entry point. Attribute user-written derive templates to their own source where possible and keep compiler-generated implementations separate. A single source pattern may lower to many comparisons, so record the chosen arm rather than counting each generated comparison.

### 2. Instrument unoptimized builds

Carry the IDs through specialization and insert probes when lowering to the control-flow representation (MIR), before emitting LLVM IR. For the first release, a thread-safe hit flag per point is sufficient. Merge flags across test processes by ID. Keep instrumentation out of ordinary builds and include the coverage mode and source inventory fingerprint in cache keys.

Have the runner collect results from completed tests. Flag a report as incomplete if a process crashes or a profile is missing. Refuse to merge profiles from different builds. Never treat missing data as evidence that a branch was skipped.

Evaluate LLVM's instrumentation profiling and coverage mapping during this stage. Avin emits LLVM IR directly, so the compiler still needs to describe how Avin source constructs correspond to counters. Compare a small native hit table with LLVM profiles on the same fixtures before choosing a reporting backend.

### 3. Expand precision and reporting

Add match arms, guards and short-circuit operands. Publish a stable machine-readable report before introducing CI thresholds. Calculate package percentages from total covered and eligible points across files. Show an empty denominator as unavailable. Keep function, statement and branch totals separate.

### 4. Validate optimized coverage

Compare the same fixtures at `-O0` and `-O2`. Check inlining, folded conditions, unreachable blocks and generic specialization. Document how optimized-away points affect the denominator before supporting optimized coverage in CI.

## Acceptance tests for the first release

- A never-called function appears with zero hits. Comments, blank lines and test helpers do not affect totals.
- A one-sided conditional reports exactly one missing outcome and its source location.
- Two generic instances exercising opposite paths cover one source decision. Creating a closure does not mark its body executed.
- Concurrent tests and separate processes merge deterministically. A missing profile produces an incomplete report.
- Editing source invalidates stale profiles. Switching coverage off produces a normal executable without probes.
- Running the SIFT suite with instrumentation preserves its test results. Compare the overlapping decisions with the Python probe and investigate discrepancies.

Coverage shows which code ran. Assertions, negative cases and independent expected values determine whether the tests would catch incorrect behavior.
