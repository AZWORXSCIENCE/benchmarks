# Mission 09 — benchmarks candidate implementation

Engineering draft only; repository remains reserved, L0, NOASSERTION. Conditional founder authorization is recorded in [Science decision 0009](https://github.com/AZWORXSCIENCE/science/blob/main/decisions/0009-mission-09-conditional-authorization.md).

16 adapted Gemini acceptance scenarios and 4 additional regression checks executed locally: 20 passed, zero failures/skips. The cases are structural/synthetic software test fixtures, not new scientific datasets or measured research results. Source model code is not redistributed: CI checks out fixed revisions and verifies the files against SHA-256 before execution. The schema files are candidate definitions, not production compatibility promises.

## Run

Use Python 3.12+; install the same structural validator dependencies as Core. Set AZWORX_ANCHORS to a directory containing the pinned repository checkouts under their repository names. From this directory run **python -B -m unittest -v**. The GitHub workflow performs the pinned checkouts.

## Limits

Deterministic counter/repeat tests and structural correctness/record gates. Resource scenarios are simulated input checks, not measured peak memory or enforced subprocess timeouts. No hardware ranking or timing claims.

Cross-lane artifact references remain versioned; validation producer status PASS/FAIL/SKIP/ERROR/NOT_RUN is accepted by Benchmark reference schema, while benchmark execution status is separate. Benchmark uses producer execution_id as result_id and checks raw artifact SHA-256 before forming a reference. Raw artifact SHA-256 differs from benchmark canonical self-hash (exclude digest field before computing). Human rights/scientific clearance remains pending. Do not deploy or release. Prior domain and Core source is unchanged.

AI assistance: Gemini research inputs; ChatGPT authored implementation and tests, corrected fixture adaptation to preserve required fields, and executed local tests. No external source text copied. No license grant.

## Bounded-worker follow-up
Linux trusted-callable worker now uses OS address-space and output file ceilings plus a parent-enforced wall deadline with kill and reap. Tests execute real timeout, memory allocation rejection and output rejection. This is not an untrusted-code sandbox, a descendant-process isolation guarantee, or measured peak RSS.
