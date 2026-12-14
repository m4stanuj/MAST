# MAST ARENA 0.1.0rc1

Standalone release candidate for **recorded benchmark comparison**, not a live agent runner. Python 3.10+, MIT, no runtime dependencies.

Build from this directory: `python -m pip wheel --no-deps . -w dist`.
Install the built wheel into a clean virtual environment. Run `mast-arena trials.json` or `python -m mast_arena.cli trials.json`.

Input: JSON list of Trial objects with suite, environment, task, attempt, agent, passed, seconds, evidence (64 lowercase hexadecimal characters), and optional cost (same currency across records). Agents must have identical task/attempt coverage in one suite and environment. Ranking is pass rate, then median elapsed time over all attempts, then agent ID. Missing costs are not invented. Evidence hashes are supplied by the caller, not authenticated or dereferenced. No live provider comparisons, hidden tests, statistical confidence claims or external execution.

This package promotes the ARENA comparator from PR #7; it is a candidate for the canonical package, not a second long-term implementation. Release gates: clean wheel install on Windows/Linux, negative input tests, independent review, provenance verification and versioned distribution. Do not call it stable until the gates pass. No PyPI publication is configured.
