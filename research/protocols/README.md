# Historical experiment protocols

Run `python research/verify_history.py` to verify indexed protocol hashes. With the extracted original evidence, add `--evidence evidence` to check byte identity and exact equality of both historical summary projections.

These eleven files are unchanged copies from the public v0.5.0 evidence archive.
They expose the original choices directly without requiring the full archive
download. [index.json](index.json) records their SHA256 values and corresponding
archive paths. Historical `final` filenames identify completed software-study
queues already made public with that release; this directory contains no later
unpublished evaluation results.

| Study | Configuration and cohort rules |
|---|---|
| Original strict pairs | [initial.json](initial.json) |
| Exact common grid and restricted windows | [phase2/config.json](phase2/config.json) |
| Ordered overlapping windows | [config](phase3/config.json), [screening](phase3/screening_protocol.json), [evaluation](phase3/final_protocol.json) |
| Independent-grid point objective | [config](phase4/config.json), [data](phase4/data_protocol.json), [evaluation](phase4/final_protocol.json) |
| Shared-time byte objective | [config](phase5/config.json), [data](phase5/data_protocol.json), [evaluation](phase5/final_protocol.json) |

The files record seed lists, channel order, input sizes, errors, windows, budgets
and planned comparisons. Use the [research history](../../docs/research-history.md)
and [experiment report](../../docs/experiments.md) to interpret cohort dependence,
fallbacks, protocol deviations and cost boundaries. A parameter configuration
is not an independent subject, and a repetition is not a new sample.

Complete source freezes, raw rows, diagnostics and deviations remain in
`relispline-0.5.0-evidence.tar.xz` on the
[existing Release](https://github.com/cabal312512/Relispline/releases/tag/v0.5.0).
The repository summaries for [strict pairs](../results/strict-pair.json) and
[common grids](../results/common-grid.json) are copied projections of those saved
records; no algorithms are rerun to produce them. `source_sha256` identifies the
published archive source, and the latter summary lists its `projection_keys`.
