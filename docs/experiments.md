# Experiments and observed limits

The research investigates three different questions: what a representation permits, how well a solver selects samples within one contract/format, and how small an actually delivered file becomes. They are reported separately. This is an implementation and bounded empirical study, not a claim of a new general simplification or CBS framework.

Public Relispline 0.5.0 renames the earlier CrossGuard implementation and updates packaging, documentation and the icon. Numerical methods and historical measurements are frozen. Archived source snapshots map measurements to the code that produced them; publication regression results are separate from historical timing. No old experiment is presented as having been rerun under the new name.

Version 0.5.1 adds the [research history](research-history.md), protocol access and reproduction checks. The tables below remain the historical five-study evidence. Later file-cost and certificate records, with r0/r1 explicitly separated, are indexed in [the certificate guide](certificates.md).

## Data, protocols and measurement

Latest point/byte studies use two independently collected datasets: UCI Appliances Energy Prediction (one house, T1–T8 temperatures, °C, 10-minute samples), and EEGMMIDB 1.0.0 (C3, C4, FC3, FC4, CP3, CP4, F3, F4, native μV, 160 Hz). Prefixes of the declared channel order give p=2/4/8. Tolerances are temperature 0.05/0.2 °C and EEG 2/8 μV. No normalization, smoothing, time shifts, missing-row deletion or favorable-crossing selection was used.

The point study used temperature starts 4096/8192/12288 and EEG S006R01/S007R01/S008R01. The later byte study fixed new temperature starts 14336/16000/17700 and EEG S009R01/S010R01/S011R01 before accessing numerical values. Each main study has 2 sources × 3 records/blocks × 2 lengths (32,128) × 3 curve counts × 2 tolerances = **72 configurations**. Three temperature blocks are not three houses. Three EEG records are three subjects, not three independent studies.

Scale uses the first declared record/block per source at n=512/2048, p=2/4/8 and the larger tolerance. Byte large-scale extensions use p=8, n=4096/8192. Temperature 8192 reuses a previously known prefix: a scale regression, not new held-out evidence. Scale and main rows can share source samples.

The latest main queue contains 1728 method/repetition rows (72 × 8 × 3), scale 84 (12 × 7), and large 12 (4 × 3): **1824 outputs**, all independently rechecked after decoding. Fixed historical outputs add **504 encoding-only rows**, without rerunning their point selection. Timings use medians of three repetitions within a main configuration; scale/large byte rows have one repetition. Percentage reductions are computed per configuration, averaged within record/block and then within source. Time summaries are medians across configuration medians. No confidence intervals or population-level significance claims are made.

Research environment: Windows 11, Intel Core i7-13650HX, approximately 23.73 GiB physical memory, Python 3.12.14, NumPy 2.5.3. One numerical worker ran at a time. Byte main methods used a 5-second cooperative budget; scale/large used 15 seconds, with a 180-second process-tree cap. Graph/state/weighted-cache allowances were 128/32/8 MiB; joint search allowed 2000 nodes. Older point baselines used their existing search-only deadline plus a separately measured mandatory audit; those totals are not artificially clipped to the search budget. Decoding, encoding, audits, retries and failed experiments are retained in records. The byte-stage ledger records **6027.35 / 21600 seconds**; it does not include this later publication task.

## Representation: fewer vertices need not mean fewer bytes

Independent-grid point minimization and common-grid point minimization solve different feasible sets. The point study compared the default witness output against a common-grid exact reference at the same strict relation/shape contract:

| Source, 36 configurations each | Mean total-vertex reduction | Mean CG04 file-byte reduction | Both models certified |
|---|---:|---:|---:|
| Temperature | 41.866% | 1.201% | 27/36 |
| EEG | 4.839% | −65.059% | 33/36 |

Negative reduction means growth. Independent CG04 repeats time/index information per curve, so EEG's smaller vertex count gave larger files in every configuration. Uncertified independent outputs are feasible upper bounds, not independently optimal representation gains.

Under the **same independent point model**, ordinary/enhanced CBS certified 49/72 configurations and witness search 60/72; local deletion certified 9/72. Median configuration totals were 88.777, 80.483, 73.204 and 70.152 ms respectively. Certification requires all three repetitions to certify. Among 49 configurations certified by both witness and enhanced CBS, the median paired time ratio was 0.992: no general speed dominance. At n=512/2048, both enhanced CBS and witness certified only 2/12 configurations. All valid unknown outcomes remain in denominators.

## A. Encoding-only comparison on fixed historical outputs

Sample indices are unchanged. Compare the historical independent CG04 file with CG05 shared events, and separately apply identical CGZ1/zlib-9 transport to both:

| Source | Raw-byte reduction | With identical zlib transport |
|---|---:|---:|
| Temperature | 29.00% | 20.24% |
| EEG | 40.10% | 14.62% |

Raw per-configuration reductions range 8.67–50.86% and 23.40–51.91% respectively. These values use the historical main witness outputs; archived detail also includes common outputs and scale re-encodings. They describe layout engineering, not better sample selection.

## B. Sample selection within the same shared format

On the new main cohort, compare raw complete CG05 shared files. BR is exact per-curve byte best response; joint is membership branch-and-bound with shared activation bounds. Every competitor keeps the same strict geometry and errors.

| Source | BR vs point-objective output, mean reduction | Positive / zero / negative |
|---|---:|---:|
| Temperature | 4.0585% | 24 / 9 / 3 |
| EEG | 0.3525% | 9 / 26 / 1 |

The point outputs here are from the new cohort and re-encoded into the **same** layout. BR need not dominate the separately budgeted point solver on every case. Joint vs BR: **1 win, 65 ties, 6 losses**. Temperature's mean joint-vs-BR reduction was −0.8425%; EEG's was zero. Development had already selected BR as the default before the new cohort was accessed.

| Method | Certified configurations / 72 | Objective of certificate | Median total seconds |
|---|---:|---|---:|
| Point solver | 54 | Total vertices | 0.1209 |
| Common exact | 72 | Common-grid points | 0.0537 |
| Fast byte start | 1 | Shared raw bytes, only via attained global bound | 0.0902 |
| BR | 2 | Shared raw bytes | 0.1790 |
| BR, paid seed selection | 2 | Shared raw bytes | 0.3488 |
| Joint | 4 | Shared raw bytes | 2.9150 |

More joint certificates did not produce stable file-size advantages. Point certificates cannot be transferred to bytes; local convergence cannot be relabeled global certification. Full lower/upper bounds, audit outcomes and memory are retained per configuration.

## C. Actual compressed files

The finite-budget product pays for candidate generation, encoding, decoding and auditing. Every CG04/CG05 and original-data candidate uses the same zlib-9 wrapper. The original reference is the smaller actually measured common-grid encoding. The point reference is its best actually measured re-encoding with the same transport.

| Source | Product vs original common file | Product vs point output's best re-encoding |
|---|---:|---:|
| Temperature | 54.5784% smaller | 2.9735% smaller |
| EEG | 6.1111% smaller | 0.8495% smaller |

Against original files, temperature improved 36/36 configurations; EEG improved 22/36 and tied 14/36. Against re-encoded point outputs, temperature improved/tied/lost 24/6/6 and EEG 27/8/1. Median product end-to-end time was 0.2777 s, maximum configuration median 4.4090 s. The separately measured all-method portfolio pays all method runs and is recorded only as an auxiliary expensive comparison; its candidates are not given free to the product.

These results must not be added to A or B. Even A's zlib column is a separate comparison, not an additive second saving.

## Scale, zero benefits and the file-growth case

All rows below use eight curves. Product bytes include CGZ1. Positive reduction means a smaller delivered file. Product timings are full measured totals and can exceed the cooperative limit.

| Source | Samples/curve | Fast retained / original vertices | Product B | Original reference B | Reduction | Product s |
|---|---:|---:|---:|---:|---:|---:|
| Temperature | 512 | 637 / 4096 | 3646 | 8214 | 55.61% | 12.453 |
| Temperature | 2048 | 3145 / 16384 | 23900 | 27330 | 12.55% | 14.120 |
| Temperature | 4096 | 16739 / 32768 | 53084 | 53084 | 0.00% | 15.643 |
| Temperature | 8192 | 65536 / 65536 | 153189 | 103111 | **−48.57%** | 16.200 |
| EEG | 512 | 4072 / 4096 | 10262 | 10262 | 0.00% | 4.713 |
| EEG | 2048 | 16292 / 16384 | 38471 | 38471 | 0.00% | 15.080 |
| EEG | 4096 | 32651 / 32768 | 71781 | 71781 | 0.00% | 12.776 |
| EEG | 8192 | 65442 / 65536 | 139267 | 139267 | 0.00% | 15.007 |

The generated [tables](tables.md) provide the complete scale timings. Fast retained counts describe its own audited output, not necessarily the product's chosen file. At temperature 2048, fast used 37406 raw shared bytes, while BR/joint spent the full budget and returned 88773/89723 bytes. Product selected a different candidate/layout. At temperature 8192 no nontrivial fast output was accepted. The product completed an early original CG05 common candidate but missed the smaller later CG04 common candidate. This is a recorded finite-budget limitation, not invalid geometry. Candidate ordering was not tuned after inspecting this final result. All eight-curve scale global byte optima remain unknown.

## Profile, targeted revision and ablations

Point search profiling found repeated exact edge-value evaluation in scalar witness cuts: 1.229 s of a 1.776 s profile. Bounded sorted witness indices reduced a later four-case profile to 0.882 s, with cuts taking 0.186 s. At equal node budgets, four paired median totals changed 302.4→97.6, 123.5→72.4, 164.9→113.3 and 46.5→29.3 ms, retaining the same paths, bounds and branches. 18432 cut queries matched scalar masks. These are improvements over this implementation's initial scalar version, not a universal CBS speed claim. Development ablations for margin/component/scalar mechanisms used 36 synthetic configurations; seed/default comparisons used 48 including real cases. Denominators must not be mixed.

Byte profiling found dense weighted-DAG relaxation dominant. Exact-integer row batching on one fixed 128-node-budget temperature 128×4 case reduced the median **6.471→2.839 s**, with unchanged 435-byte output and 393–435 bounds. Three other profiled cases had no stable improvement. Initial block-local seeding **worsened temperature** because it spent the budget improving a prefix while leaving a costly suffix. The revision retained a whole-curve chord incumbent and improved completed blocks only.

On known 8×2048 development cases, chord→hybrid changed temperature median vertices 8688→2741 and shared bytes 83778→33056, at 2.373→9.652 s; EEG 16384→15713 and 157856→152475 bytes, at 1.219→7.809 s. These pre-stop-fix development measurements are not new held-out evidence or fresh publication reruns.

Final-seed 128×4 ablation (5 s budget): temperature BR/joint/no-price/no-cost-branch/no-cache all returned 435 bytes, bounds 393–435; totals approximately 0.617/5.000/3.440/0.658/5.000 s. EEG all returned 5489 bytes, bounds 3986–5489; totals 0.303/2.924/0.730/0.339/5.000 s. Every result was globally unknown. No mechanism won universally. Disabling cost branching is an ablation, never an alternate global-optimality argument.

<img src="figures/budgets.svg" alt="Saved development budget sweep, 1/5/15 seconds" width="900">

A supplementary descriptive budget sweep used known development data: two 128×4 cases, BR/joint, 1/5/15 seconds, three repeats (36 rows). Temperature BR medians were 1213/1139/1139 bytes, joint 1213/1205/1139; EEG both 5854 at every budget. No optimum was certified. This post-freeze diagnostic neither created new independent samples nor selected final parameters.

## Earlier questions and lessons

Independent upstream LTTB selects `[0,3,9,17,19]` and `[0,6,9,13,19]` on the constructed ordered pair and introduces four crossings. Both original JavaScript and the supplied Python example were checked. This demonstrates a contract difference, not a defect or general failure rate of LTTB. The original strict heuristic study found corridor 2.6425% smaller than best(anchor,local) over 96 held-out input/epsilon pairs from 32 inputs, with median algorithm time ratio 1.3014. Its 20 small exact-reference cases did not separate local and corridor. These data motivated an exact sweep, not a claim of general superiority.

The strict sweep's fixed later matrix completed 408 strict and 408 restricted-window method rows, with independently audited outputs and exact scale tests through 2048 samples. Quadratic arithmetic work replaces repeated cubic scans under the unchanged strict contract; precision-dependent bit costs remain.

The ordered-window study used a **crossing-screened development-prefix cohort**, not an unconditional distribution of real signals. It accepted EEGMMIDB and MIT-BIH by a predeclared order/eligibility rule; a third candidate was not read. Final EEG S002–S004 and ECG 101–103 each supplied two 256-sample blocks. Four of 12 blocks had no crossings, three contacts and one overlap; none was removed. Among 96 positive-delta configurations, direct support rose from 42 to 64, while among crossing-containing configurations it rose from 10/64 to 32/64. Rule relaxation reduced knots by 2.385872% in the prespecified hierarchical mean; exact vs the strengthened same-contract local baseline reduced 0.201474%, with **91/96 ties**. All five local improvements came from the first block of ECG record 102. EEG had no same-contract improvement. These percentages are not strict-contract algorithmic gains.

## Correctness checks and deviations

Small references enumerate **complete outputs**, without solver edge predicates filtering them. Ordered-window checks covered 3357 input/parameter groups and 56457 outputs; both exact backends matched minimum knots. Point checks cover exhaustive small independent outputs and branch coverage. Byte development used 22 cases; later holdout used 24 cases and 3936 combinations. The holdout rerun after the stop repair is the same cohort, not an extra sample. The supplied byte example was independently enumerated over 237568 shape-feasible combinations: minimum-point 10-vertex output costs 172 toy bytes, while an 11-vertex output costs 167. Actual CG05 with A/B/C names gives 231 versus 226 bytes.

Preserved deviations and failures:

- Early Windows worker timeout handling could kill a virtual-environment launcher while leaving its child alive. The duration of one historical background run cannot be recovered. Later process-tree supervision repaired accounting; no missing duration was invented.
- The restricted-window study's UI QA submitted the full real prefix to a local backend before formal processing. No result was read or used for tuning, but those real blocks are **cases**, not clean unseen holdouts.
- Ordered-window's initial local baseline was weak (76 vs strict 48 points on an ECG development case). A paid strict-exact seed strengthened it; initial and revised records remain.
- The first byte final queue exposed unnecessary work after lower and upper bounds already met. Two files received a stopping-only repair; three failing tests, the full first queue, both freezes and a complete same-cohort rerun remain. Main conclusions use the `r1` queue.
- An initial budget plot clipped a longer timing curve by fixing limits too early. Only plotting was repaired; numeric records are unchanged. The public figure is regenerated from saved values.

The development workspace's final source suite passed 545 tests. Publication repeats regressions after renaming and packaging, checks decoded outputs, installs distributions in clean local environments and inspects the public artifacts; those outcomes are in [release validation](../research/release-validation.json). Finite test counts are evidence of testing, not proofs of novelty or universal correctness.

## Evidence and interpretation

The [evidence index](../research/README.md) maps every cohort, protocol, raw result and historical source. [Generated tables](tables.md) retain all main configurations and scale rows through CSV companions. The Release archive preserves original numeric values, failed/unknown statuses and source hashes; only path prefixes and text serialization are normalized. No original task prompts, private development dialogue, environment trees or old installers are redistributed.

The main capabilities are usable strict relation-preserving simplification, exact common-grid search, auditable independent-grid outputs and explicit byte costs. Known limits include exponential joint search, expensive exact arithmetic/audits, minimal EEG compression at scale, data dependence, and a finite product portfolio that can miss a better original encoding. No external database compressor or topology package was benchmarked under an equivalent contract.
