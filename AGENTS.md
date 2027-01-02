# Weftlark Protocol · instructions for coding agents

See the [project index](https://github.com/genglyu/weftlark) for repository ownership and [compatibility](https://github.com/genglyu/weftlark/blob/main/COMPATIBILITY.md) for cross-language checks.

This repository specifies observable behavior. The reference Rust implementation lives in a separate repository. Run the commands below from this directory with Python 3.10+. They use the standard library and no device.

Use [the implementation directory](README.md#选择实现) for language-specific code. This repository owns the shared semantics, test vectors and offline tooling. Keep the checker independent of all three implementations.

## Answer an integration question

For bounded thinking, query `python3 -B reference.py --topic deliberation-v1`. Separate actuator tracking from task progress. Reserve time for action, verification and fallback. Exercise an exact fit, late handback, changed evidence and an unasked case. Read the [timing projection](formal/Deliberation.lean).

For competing explanations, query `python3 -B reference.py --topic hypothesis-v1`. Keep possible cases separate from prediction methods. Check the same program in each case, including conflicts and missing forecasts. Compare the [planning projection](formal/Hypothesis.lean) and report regressions against every frozen version.

For an adaptive model, query `python3 -B reference.py --topic model-revision-v1`. Bind each question to an immutable prefix. Test an expired read and a measured zero. Compare the original, masked and revised runs at every planned start, including unused opportunities.

For a simulated outside world, query `python3 -B reference.py --topic sensor-view-v1`. Bind each audience before the trial. Compare decisions on identical prefixes and score hidden truth only after closing the run.

For shared advice to skip work, query `python3 -B reference.py --topic reconsideration-v1`. Preserve the receiver's local evidence, last available plan and review deadline. Count avoidable exits and displaced successes alongside cost.

For active observation, query `python3 -B reference.py --topic active-observation`. Keep both off-diagonal decisions for each start. Account for additional observations and late answers separately.

For multiple readings of one event history, query `python3 -B reference.py --topic evidence-window-v1`. Check phase and timing before combining readings. Keep archived results separate from reruns with added instruments.

When a change affects both behavior and acceptance, query `python3 -B reference.py --topic cross-review-v1`. Freeze the evaluation before revealing holdouts. Compare both graders on each original trace. A successful offline comparison grants no authority.

If the last candidate disappears, query `python3 -B reference.py --topic completion-v1`. Look for the original roster, item evidence and any required coverage witness. Only the verifier can use that grade in C4.

For a first application, query `python3 -B reference.py --topic feedback`. The [feedback case](examples/decisions/feedback.md) covers stalled motion, help, stale candidates and shared measurement errors. Its application table adds no required wire fields.

Find sources by stable ID with `python3 -B reference.py --topic use-v2`. Use `--topics` or [topics.json](reference/topics.json) for all subjects. Each entry identifies its document, local assets, checks and related reading. Follow the document for exact dependencies and supported versions. [Profiles](profiles/README.md) and [application examples](examples/README.md) have different scopes.

1. Read [VERSION](VERSION) and the relevant section of [SPEC.md](SPEC.md). Start with [the four-case walkthrough](guides/getting-started.md) if the task is unfamiliar.
2. Run `python3 -B reference.py --operation commit` for one operation's required fields, authorized role and a successful example locator. Follow the returned `example.case` with `python3 -B reference.py --case C1-01`. Step numbers start at 1. The full list is in [catalog.json](reference/catalog.json).
3. Compare `C2-01` with `C3-01` for an answer that arrived after revocation. Use `C4-01` for an acknowledgement with no proof of effect. Check `W-02` for malformed lines. Keep the exact `line` string when testing an adapter.
4. Use the [event](reference/event.schema.json) and [reply](reference/reply.schema.json) schemas for parsed base objects only. Validate duplicate keys, integer literals and encoding before relying on the parsed value. An event can have the right shape and still be rejected for its role, timing or state.

## Change a rule or a fixture

Read [naming, layout and change rules](CONTRIBUTING.md) first. Keep a single authoritative topic under its section, co-locate data, link the section index and add independent tests in [checks/](checks/README.md). Use stable lower-case topic IDs such as `use-v2`. Preserve the exact case and spelling of wire tokens. Never infer a grant from a component name.

For control and evidence changes, read [the mathematical model and limits](FORMAL.md). Compare [Control](formal/Control.lean) and [Evidence](formal/Evidence.lean) with the affected trace. With Lean 4.24.0, run `python3 -B formal/check.py` or `python3 -B formal/mutations.py` for the proofs plus negative controls. Keep the theorem statement independent of the guard under test. The proofs apply to projections of accepted facts. Never infer adapter, timing or hardware guarantees from them.

- Authoritative sources are [SPEC.md](SPEC.md), [wire.json](base/wire.json), [suite.json](base/suite.json) and [dimensions.json](base/dimensions.json). Identify the specific optional profile when applicable. The base catalog does not include profile envelopes.
- Write the expected reply independently of the adapter. Pair a permitted case with a nearby rejection. Check the [version rules](README.md#维护约定) before changing input meaning or authority.
- Regenerate derived files with `python3 -B reference.py --write`. Review the patch. Run `python3 -B reference.py --check`, `python3 -B conformance.py --lint` and `python3 -B -m unittest discover -s .`. With `jsonschema` installed, discovery also validates Draft 2020-12 and the full base corpus.
- For an actual adapter use `python3 -B conformance.py -- ./my-adapter` with an offline simulated writer. A lint result only describes the corpus. Report the revision, profile, command and first differing event.
- A reference example carries no authority to issue commands, approve a behavior or report a physical result. Keep private observations and deployment credentials out of public reproductions.
