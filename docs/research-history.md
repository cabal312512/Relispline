# Research history

Relispline developed through five software studies: strict two-curve
simplification, an exact common-grid sweep, ordered event windows,
independent-grid point search, and shared-time byte costs. This page connects
their questions, implementation decisions and observed limits. It is based on
the historical evidence already published with [v0.5.0](https://github.com/cabal312512/Relispline/releases/tag/v0.5.0).
The subsequent file-cost, certificate and interruption-revision studies are now included through the [certificate collection](certificates.md). Their original code rounds and observed data remain distinct from this publication adaptation.

The current library is one implementation. Historical source is reconstructible
from the evidence archive; old package trees and installers are not duplicated
in the main code path. The internal names CrossGuard and phase identifiers remain
in preserved measurements so that a result can still be traced to its source.

## Map of the studies

| Study | Question | Implemented response | Reading and saved evidence |
|---|---|---|---|
| Strict pairs | Can sample selection preserve the complete relation of two interpolated records? | Independent continuous-domain auditors, feasible heuristics and a small exact reference | [Methods](methods.md), [strict-pair summary](../research/results/strict-pair.json) |
| Common-grid sweep | Can the same strict point objective be solved more efficiently? | Incremental shape envelopes, exact relation checks and online shortest paths | [Common-grid summary](../research/results/common-grid.json), [protocol](../research/protocols/phase2/config.json) |
| Ordered events | Can crossing windows overlap without losing event identity? | A separate ordered-window contract, full-output event auditor and exact shortcut solver | [Event results](../research/results/events.json), [screening](../research/protocols/phase3/screening_protocol.json) |
| Independent grids | What changes when each of 2–8 curves keeps its own indices? | Complete single-curve shape graphs, CBS controls and conflict-witness branching | [Point results](../research/results/points.json), [protocol](../research/protocols/phase4/final_protocol.json) |
| Actual bytes | Can selected vertices share clock information, and does byte-aware selection help? | CG05 encoding, exact per-curve best response, joint membership search and finite file selection | [Byte results](../research/results/bytes.json), [formats](formats.md), [protocol](../research/protocols/phase5/final_protocol.json) |

The first two studies minimize common knots. The fourth minimizes total retained
vertices on independent grids. The fifth also distinguishes a fixed raw-layout
objective from final transported bytes. These objectives have different feasible
sets or costs, so their improvements are reported separately.

## 1. Strict pairs: define the contract before comparing methods

The reference signal is the linear interpolation of the stored samples.
Outputs retain unchanged original vertices, satisfy a continuous vertical-error
bound, and preserve exact three-valued pair signs. Crossings, contacts, equality
intervals and their boundaries all belong to the contract.

The supplied independent-LTTB example was run and checked against upstream
JavaScript. On this constructed input, the original curves remain ordered,
but separately chosen sample grids introduce crossings. The example identifies
a difference in guarantees; it does not establish a general failure rate for
visual downsampling. The [Python fixture](../tests/fixtures/lttb_order_counterexample.py)
is runnable without dependencies.

Anchor, local deletion, release and corridor methods supply feasible outputs.
Complete small-output enumeration provides a separate reference. The historical
pilot stopped before its full schedule finished: timeout and unexecuted rows
remain part of the evidence. Its completed held-out partition contains
96 input/tolerance pairs from 32 inputs; parameters are not independent samples.
Corridor saved about 2.643% of common knots against the better of anchor and local,
with a median algorithm-time ratio of about 1.301. The small exact cases did not
separate local and corridor. This motivated a more efficient exact solver.

## 2. Common-grid sweep: retain the objective, reduce repeated work

The original complete shortcut solver rescans interior vertices for each edge.
The sweep advances each start index once, maintains slope constraints, and
relaxes shortest-path distances in increasing index order. It uses quadratic
arithmetic work and linear working items; exact rational bit costs and output
audits remain separate. Filtered and Fraction backends are both retained.

The standalone [quadratic probe](../tests/fixtures/quadratic_probe.py) was treated
as a check rather than a production kernel. Edge decisions were compared with
direct interval checks and complete-output enumeration, including irregular
clocks, contacts, overlaps and extreme binary64 values.

The historical paired matrix completed 408 strict and 408 restricted-window
method rows. Both exact backends agree on all 64 synthetic strict
input/tolerance pairs and four real case pairs. Corridor was already optimal
on 42 of the 64 synthetic pairs. Exactness has a cost: the sweep does not
uniformly beat heuristics or the old scanner on small dense-crossing inputs.
Timed-out searches return valid incumbents with unknown optimality.

The temperature blocks in this study are case studies. A pre-freeze UI check
may have processed the full local prefix; no resulting values were used for
tuning, but these blocks are not described as clean unseen real holdouts.

## 3. Ordered windows: a separate guarantee

The initial window mode required disjoint internal windows. The later
`event_window_ordered` mode matches output crossings to input crossings in
order, preserves count and direction, and bounds each crossing's displacement
by the declared delta. Window overlap alone is permitted. Contacts, overlap
intervals and endpoint zeros retain explicit strict fallback behavior.

The real-data cohort was selected by a declared source order and screening
rule. Zero-crossing and fallback blocks were retained. On the 96 positive-delta
configurations, direct support increased from 42 to 64. The source-balanced
mean knot reduction from changing the contract was 2.385872%; the exact solver's
gain against its strengthened same-contract local baseline was 0.201474%,
with 91 ties. These are distinct comparisons. All five same-contract improvements
occurred in one ECG block; EEG had no such improvement.

An initially weak local baseline was replaced by a paid strict-exact seed.
Both versions remain in the archive. A stronger control was more informative
than presenting an easy win against the first implementation.

## 4. Independent grids: representation and solver effects differ

The independent-grid engine gives each curve its own original-index subsequence.
Every output still undergoes a separate whole-domain relation audit. Single-curve
shape paths yield point lower bounds; ordinary and enhanced CBS are controls.
Witness branching groups conflicting edges using exact values at a violating
time. This specializes existing conflict-based search rather than introducing
a new general CBS method.

On the 72 historical configurations, witness search certified 60 point optima
and enhanced CBS 49. Among the 49 configurations certified by both, the median
paired time ratio was 0.992, so certification coverage and runtime dominance
are separate observations. At the larger paired sizes, both certified only
2 of 12 configurations.

Independent grids reduced mean retained vertices against the common-grid
reference by 41.866% on temperature and 4.839% on EEG. Those figures do not
imply byte savings: the original independent layout repeats clock information,
and EEG files grew in every main configuration. Uncertified outputs remain
feasible upper bounds rather than proven independent-grid optima.

Profiling identified repeated exact edge-value calculations. Sorted witness
indices reduced that cost while preserving the cut masks, paths and bounds.
The [experiment report](experiments.md#profile-targeted-revision-and-ablations)
records the local before/after profiles and ablations, including their different
denominators and implementation-specific scope.

## 5. Shared-time bytes: evaluate the encoded artifact

CG05 stores a union of used timestamps, per-time membership masks and unchanged
values. Deduplicating time information is layout engineering. The study therefore
keeps three comparisons separate: re-encoding fixed selected indices, choosing
indices within one shared format, and selecting an actual transported file.

For the raw shared format, exact per-curve best response solves a weighted
shortest-path problem while other outputs are fixed. Joint membership search
also branches on cost choices when geometry is conflict-free. Geometric
feasibility alone is not a byte-optimal termination condition.

In the new historical byte cohort, best response saved mean raw bytes of
4.0585% on temperature and 0.3525% on EEG against point outputs encoded in the
same format. Joint search beat best response in one configuration, tied in 65
and lost in six; best response remains the default research method.

Profiling led to exact-integer row batching. Block-local seeding initially
worsened temperature performance by spending time on a prefix and leaving
an expensive suffix. The revision retained a whole-curve chord incumbent
and accepted improvements from completed blocks. Paired profiles, the failed
revision and ablations are preserved, rather than replaced by the successful run.

The finite file portfolio has a recorded limitation: temperature at eight
curves and 8192 samples produced a file 48.57% larger than the separately
measured best original reference. EEG scale gains were zero. The runtime
code in 0.5.1 remains the 0.5.0 numerical implementation; the historical
failure is neither erased nor presented as repaired by documentation.

## What is preserved and how to reproduce it

[Validation](validation.md) explains the independent checks and status meanings.
[Reproduction](reproduction.md) separates fresh small examples from historical
table regeneration. [Protocol files](../research/protocols/README.md) expose
seeds, cohort selection, tolerances and resource limits directly in the repository.

The Release archive retains detailed rows, failure states, freezes, profiles,
data provenance and reconstructible historical source. The repository keeps
compact summaries and an index instead of copying the entire archive into Git.
Neither timing repetitions nor same-data correction runs create new independent
samples. Unknown certificates remain unknown.

## Later studies: file costs, necessary points and interruption behavior

The file-cost study widened the delivered-format controls: compact original-index layouts, common/independent layouts, dense lossless FPZIP and identical transport choices. Error-only RDP, monotone cell/full-edge repair, graph-based root certificates and paid multistart BR were compared under explicit budgets. A baseline-first product preserves its actually completed original reference. External ZFP outputs use changed coordinates and are recorded as a separate representation, including failed geometric audits. This study added EEG S013–015 and electricity MT009–032 by a predeclared metadata protocol; unavailable EEG lengths and failures remain visible.

The deterministic-certificate study moved root-domain inference before complete shape-graph construction, introduced conservative span domains, support/path closure and implicit constant-curve graphs, then profiled exact value evaluation and run-length constraints. Complete-output enumeration, direct/affine and scalar/run equivalence checks, independent source decoding and root witnesses tested these mechanisms. Existing first-study final data became known development inputs. A separately fixed S016/MT033–040 matrix compared three paid pipelines, not parameter-filtered favorable cases.

The interruption revision retained completed bounds and audited incumbents when later work stopped, and placed repair initialization inside its stop handler. It reran all eighteen existing method/configuration pairs on the same six inputs. These r1 records supersede incomplete state reporting for method comparison, but do not add an independent validation cohort or justify causal speed ratios across rounds. Candidate and delivered output counts, graph completion, unfinished root work and full workflow time are reported separately. None of the eighteen r1 rows certifies a global point optimum; tight bounds and zero file gains both occur.

The [portable module and evidence guide](certificates.md) links all raw records, protocols, source identities and supported reproduction commands. Full proof drafts and internal decision reports are not software artifacts and are excluded.
