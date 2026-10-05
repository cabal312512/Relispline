# Evidence index

Start with the [research history](../docs/research-history.md) for the five original software studies and their failed approaches. The [protocol index](protocols/README.md) exposes the historical experimental design without downloading the archive. Version 0.6.0 additionally ships the portable [certificate engine](../docs/certificates.md) and the later studies' saved evidence. This publication runs only representative/regression checks; it does not create a new evaluation cohort.

The main repository presents one current implementation. The [v0.5.0 Release](https://github.com/cabal312512/Relispline/releases/tag/v0.5.0) carries one curated `relispline-0.5.0-evidence.tar.xz` with detailed outcomes and reconstructible source. `evidence-manifest.json` records its size, SHA256 and inventories. It contains no old installers, environment trees, original task prompts or private conversations.

| Question | Repository summary | Archive records and code |
|---|---|---|
| Visual sampling vs strict relation/error contracts | [Strict-pair pilot](results/strict-pair.json), integrated experiment report | `results/pilot`, `results/exact-*`; v0.1.0 source; upstream LTTB check and licensed JS |
| Exact common-grid sweep and restricted windows | [Common-grid summary](results/common-grid.json), methods | `results/phase2`, `protocols/phase2`; v0.2.0 source |
| Ordered overlapping event windows | `results/events.json` | `results/phase3/final`, screening/protocol/deviation records; v0.3.0 source |
| Independent-grid point objective, CBS and witnesses | `results/points.json` | `results/phase4/final`, `scale`, development and profile revisions; v0.4.0 and point freezes |
| Fixed-index re-encoding | `results/bytes.json`, encoding-only table | `results/phase5/reencoded04`; historical point outputs unchanged |
| Same-format BR/joint and actual compressed files | `results/bytes.json` | `results/phase5/final_r1`, `scale_r1`, `large_r1`; `byte-final-r1` source |
| Profile, failed block revision, ablations, budget sweep | `results/budgets.json`, experiment report | `results/phase5/development`, `revision1`, `revision2`, `revision2_final`, `budget_curves`, profile text |
| Stop-condition repair | Experiment deviations | First `final/scale/large` queue, both freezes, source diff, failed test log and complete `r1` rerun |
| Inputs and legal source | `NOTICE.md` | `data/`, provenance, raw prefixes, download/range/hash records |
| Tiny exact references and decoded re-audits | Methods and validation sections | Oracle, counterexample, recomputed-output and source-decoding records |

`manifest.json` pairs original and published content hashes. `source/snapshots.json` maps historical paths to deduplicated content in `source/objects/`. Numeric rows retain historical `crossguard` package/version labels to preserve identity; current interfaces use `relispline`. A changed representation, an encoding change and a sample-selection algorithm are separate experimental factors.

The archive excludes duplicated final-row checkpoints/spec wrappers, routine launcher logs, private-path-bearing binary profiler dumps (text summaries are retained), browser state/screenshots, obsolete report renderings and repeated distribution snapshots. Failure and unknown records, both numerical freezes around the stop repair, and complete formal rows are retained. The full pre-publication local workspace remains separately backed up and is not a public artifact.

See [reproduction instructions](../docs/reproduction.md) for aggregate regeneration, raw-row equality checks, source restoration and fresh representative runs. All public table/figure generation scripts use stored observations; no favorable-run selection is performed.

## Certificate collection

The separate `relispline-0.6.0-certificate-evidence.tar.xz` supplies the later file-cost, certificate development/validation and same-data interruption revision. [Its manifest](certificate-evidence-manifest.json) pins the attachment; [source correspondence](certificate-source-map.json) identifies publication adaptations. Compact [file-cost](results/file-cost.json), [original certificate](results/certificates-r0.json) and [r0/r1](results/interruption-r1.json) summaries link to the raw collection. Use `certificate_results.py` for tables and `reproduce_certificates.py` for fresh small checks. The original five-study archive remains separate and byte-identical.
