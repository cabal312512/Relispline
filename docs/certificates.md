# Original-vertex certificates

Relispline 0.6.0 includes the deterministic necessary-point and safe graph-reduction implementation. It is an experimental, separately named API; the existing library, CLI and interface defaults are unchanged. The implementation is adapted from the frozen r1 research code by replacing workspace imports with package-relative imports. [Source correspondence](../research/certificate-source-map.json) records this mapping. Historical timings belong to the original snapshots, not to a rerun of the package adapters.

## Contract and outputs

Inputs share an increasing clock. Each of 2–8 output curves retains unchanged original samples on its own subsequence. Continuous vertical error is bounded per curve, and the exact three-valued signs of protected pair differences are preserved over the full interval, including roots, contacts and equality intervals. The certificate routine operates on the supplied binary64 values using exact rational fallback; it does not infer necessity from a generic-position assumption about measured data.

`certify_vertices` builds conservative span domains without a full shape graph, matches covering chords at each strict interior root, and commits endpoints only after that root's complete join finishes. A timeout leaves previous necessary indices intact and unchecked domains conservative. These indices must occur in every legal output; they are not themselves a jointly feasible output or a bit lower bound.

The `pregraph_closure` pipeline builds shape edges between consecutive necessary vertices and performs support and path closure. `full_graph_none` builds the complete shape graphs without relation propagation; `full_graph_endpoints` adds endpoint propagation. All three use the same monotone relation-repair backend and the same paid encoding portfolio. Constant-curve domains may use an implicit complete graph. Complete-output enumeration and the independent witness checker exercise the reduction separately from the shortcut predicate.

For an audited candidate, `L <= P* <= P`. `(P-L)/P` is the candidate-normalized gap; `(P-L)/L` bounds relative excess over the point optimum when L is positive. They have different denominators. A file delivered by falling back to the full input has its own point count; the candidate's gap is not attached to it. No compressed-file optimum is certified.

## Install and run

Use the project-local environment described in the README:

```sh
python -m pip install --cache-dir .cache/pip '.[certificates]'
python -m relispline.certificates certify examples/bytes.csv --columns A B C --epsilon 2 0 0 --core-budget 5 --out out/necessary.json
python -m relispline.certificates compress examples/bytes.csv --columns A B C --epsilon 2 0 0 --core-budget 5 --out out/certified.rlc --report out/certified.json
python -m relispline.certificates audit examples/bytes.csv out/certified.rlc --columns A B C --epsilon 2 0 0
python research/reproduce_certificates.py --out out/certificate-checks.json
```

NumPy is sufficient for `certify_vertices`. File selection additionally uses FPZIP and Zstandard from the `certificates` extra; they are installed dependencies, not vendored project code. The optional `comparison` extra includes ZFP for decoding the historical external-control files. Outputs refuse to overwrite existing files.

```python
from relispline.certificates import certify_vertices, compress_certified

x = [0, 1, 2, 3]
series = {"A": [-4, -1, 1, 4], "B": [4, 1, -1, -4]}
certificate = certify_vertices(x, series, epsilon=2, core_budget=5)
blob, report = compress_certified(x, series, epsilon=2, core_budget=5)
assert report["candidate"]["L"] <= report["candidate"]["P"]
assert report["delivered_bytes"] <= report["baseline_bytes"]
```

Core budgets exclude the full-original reference, the frozen 15-second repair allowance, encoding and independent audits. Cooperative deadlines are not hard wall-time caps. Graphs and exact chord joins can be expensive on large dense domains. Interrupted graph construction cannot supply a complete-graph bound. Repair preserves an already audited incumbent, and final delivery selects the smaller of the completed candidate and the actual full-input reference constructed in this call. This is a finite portfolio guarantee, not superiority to every lossless encoder.

The research codecs retain clock, names, tolerances, relations and actual coordinate values. Regular-clock omission is enabled only after bitwise reconstruction agrees; ragged FPZIP variants retain a complete coordinate skeleton. Original and candidate outputs receive the same applicable raw/zlib/Zstandard transport and codec options. Every selected file is decoded and re-audited against caller-supplied data and tolerances. Existing CG04/CG05/CGZ1 formats remain supported; the interface does not use these research codecs by default.

## Saved evidence and interpretation

[v0.6.0](https://github.com/cabal312512/Relispline/releases/tag/v0.6.0) supplies the certificate evidence archive, including the file-cost study, certificate development and complete 18-row r1 paired regression. [Archive inventory](../research/certificate-evidence-manifest.json), [file-cost summary](../research/results/file-cost.json), [r0 summary](../research/results/certificates-r0.json) and [r0/r1 comparison](../research/results/interruption-r1.json) retain source identity and unavailable/unknown cases. The archive includes raw attempts, decoded files, data provenance, profiles, ablations and reconstructible numerical source.

The initial file-cost cohort has 51 scheduled configurations; three length-ineligible EEG configurations remain explicit. The later certificate evaluation uses S016R01 and MT033–040 at 512/2048/8192 samples, eight curves, and three controls. The r1 run uses these same six configurations to repair interruption handling; it is not additional unseen validation. Correlated sizes and timing repetitions are not independent samples. r0 and r1 latencies remain separate.

The paired records demonstrate both stronger point bounds and unfavorable file outcomes. At Power 8192, the r1 candidate has `L=30509`, `P=31010`, a relative-excess upper bound of `501/30509` (about 1.642%); its 65418-byte candidate exceeds the 64478-byte reference, so the delivered file is the reference. At EEG 8192, the pregraph candidate is 106571 bytes against 90043 original bytes, again delivering the reference. Some smaller power inputs save bytes. No method certifies a global point optimum on all these configurations, and fewer candidate pairs alone is not a runtime speedup.

To regenerate tables and verify the attachment:

```sh
python research/certificate_results.py --out out/certificate-tables
python research/verify_evidence.py evidence
python research/verify_certificate_rows.py evidence --reaudit
python research/certificate_results.py --evidence evidence --out out/certificate-tables-verified
python research/reproduce_certificates.py --evidence evidence --out out/published-EEG-check
python -m pytest tests/test_certificates.py
```

Extract the new archive into a fresh `evidence/` directory. This archive and the older five-study archive are distinct collections with compatible verification tooling. Source databases and dependencies are not bundled; licensed derived inputs and acquisition metadata suffice for the supported representative checks. General-position proof drafts, manuscripts and internal research decision reports are outside the software evidence collection.
