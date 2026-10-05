# Reproduction

For the 0.6.0 necessary-point implementation and the later evidence collection, use the separate [certificate reproduction guide](certificates.md). The commands below cover the original five-study collection. Legacy numerical routines retain their behavior; certificate methods have their own source correspondence and saved code rounds.

Two paths are deliberately separate. Regenerating a historical table does not rerun an algorithm. A fresh representative check is a new execution, not a replacement timing for the frozen queue. Use Python from a project-local virtual environment as in the README.

## 1. Regenerate saved tables and figures

```sh
python research/summarize.py --out out/tables
python research/verify_history.py
python -m pip install --cache-dir .cache/pip matplotlib==3.10.0
python research/plot.py --out out/figures
```

Tables require only the standard library. Plotting is optional and uses matplotlib; it is not a runtime dependency. Set `MPLCONFIGDIR` to a project-local cache when needed. `research/results` contains every configuration's published aggregate, bounds, statuses and measurement summaries. CSV outputs expose all main/scale configurations, not just favorable cases. Figure axes, units and groupings are specified in the scripts and [experiments](experiments.md).

To independently rebuild **all byte configuration aggregates from original measured rows**, download `relispline-0.5.0-evidence.tar.xz` and `SHA256SUMS` from the [Release](https://github.com/cabal312512/Relispline/releases/tag/v0.5.0). Check the archive's SHA256 before extracting it into `evidence/`:

```sh
python research/verify_evidence.py evidence
python research/verify_history.py --evidence evidence
python research/summarize.py --evidence evidence --out out/raw-recomputed
```

The latter reads all 1824 final and 504 fixed-index re-encoding rows, recomputes the same medians/stratified means and requires exact equality with every saved byte aggregate. It does not rerun or retime solvers. Input and output coordinates and per-format audits remain in the archive.

## 2. Run representative calculations

```sh
python research/reproduce.py --out out/representative.json
python -m pip install --cache-dir .cache/pip '.[dev]'
python -m pytest
```

This compares the strict scanner and both exact-sweep arithmetic backends with an independent auditor; checks restricted and ordered windows and an explicit strict fallback; runs the byte counterexample with point/BR/joint methods; encodes, decodes and re-audits with two auditors; checks independent grids; and compresses a small temperature development excerpt. It performs no download and no large benchmark campaign. Results refuse to overwrite an existing output. Version 0.5.1 retains the 0.5.0 numerical implementation; only runtime version metadata changes. The [source mapping](../research/source-map.json) records the earlier publication correspondence.

## Historical source and complete protocols

The evidence archive deduplicates source files into SHA256-addressed objects. Snapshot maps reconstruct code, not merely an unavailable commit hash:

```sh
python research/restore_source.py evidence v0.4.0 --out out/historical-point
python research/restore_source.py evidence publication-base-0.5.0 --out out/historical-byte
```

The restoration tool supplies a clearly labeled minimal README for historical package metadata because redundant reports are not archived. Restore data from the archive into the corresponding relative paths when running old data-dependent scripts.

Use an isolated environment for reconstructed historical packages (`crossguard`), never the current `relispline` namespace. `byte-final-r1`, `byte-first-freeze`, `byte-initial`, `point-final` and `point-initial` are numerical overlays; apply a desired overlay over the relevant complete base in a separate work directory after checking its manifest. The restore tool intentionally refuses existing directories; use a separate overlay directory and explicitly copy selected files. Restoring an old implementation does not grant permission to reuse its final data as unseen development evidence.

Fixed evaluation scripts, seeds, options, limits and source URLs are under reconstructed `benchmarks/` and `research/`; original phase identifiers remain only as experiment identities. The [protocol index](../research/protocols/README.md) gives direct-access configurations. Full historical campaign scripts may expect their recorded workspace/data layout and budget ledgers; representative checks above are the supported lightweight reproduction entry. Long full campaigns are optional and require explicit new output locations and fresh budget accounting, not overwriting saved rows.

## Data acquisition and transformations

The archive includes bounded redistributable raw prefixes and derived CSVs with [licenses](../NOTICE.md). Temperature comes from the pinned author CSV revision; EEG/ECG use versioned PhysioNet URLs. `data/**/provenance.json` and download ledgers record exact ranges, hashes, channel labels, calibration and units. Reconstructed acquisition scripts implement the documented byte-range requests and rational EDF/WFDB decoding; they refuse unsupported formats. Reusing archived prefixes is sufficient to inspect historical inputs. Network redownload is optional and must match recorded bytes/hashes rather than silently adopting a changed upstream file.

## Interpretation and portability

Python and NumPy versions, Windows hardware, worker budgets, repetitions and audit cost boundaries are recorded in protocols/raw results and summarized in the experiment report. Wall-clock-limited search can visit a different frontier on a different machine, changing an unknown incumbent or certificate rate. Mathematical contracts and audits are the portable comparison, not bit-identical runtime. A fresh run does not supersede measured historical costs.

Paths pointing into a developer workspace/home were replaced in publication copies by `<workspace>/` and `<user>/`; JSON whitespace was normalized, compressed JSONL expanded, and repeated source content deduplicated. Numbers, arrays, labels, group membership and failure states were preserved. Original hashes and published hashes are paired in the evidence manifest. Local environments, credential stores, prompts, private dialogue and routine duplicate process wrappers are excluded. This affects reconstruction of machine-specific orchestration paths, not numerical inputs or results.
