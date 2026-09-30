# Contracts, algorithms and independent verification

## Mathematical input and output

Let `x[0] < ... < x[n−1]` be finite binary64 times and `f_c` the piecewise-linear interpolation of column c, for `2 ≤ p ≤ 8`. Stored values are interpreted as exact rational numbers. Curve c retains an original-index subsequence `I_c` containing both endpoints. Retained coordinates are unchanged. Its output interpolation `g_c` must satisfy `|f_c(t)−g_c(t)| ≤ epsilon_c` throughout the closed domain. For every protected pair `(a,b)` in R:

\[
\operatorname{sign}(f_a(t)-f_b(t))=\operatorname{sign}(g_a(t)-g_b(t))\quad\text{for every }t.
\]

This preserves the entire zero set: crossing locations, isolated contacts, overlap intervals and endpoint equality. Epsilon is a shape allowance, not a tolerance on relative signs. No near-zero threshold forgives relation violations.

The **common-grid model** adds `I_1=...=I_p`. The **independent-grid model** permits different subsequences. Every common-grid solution is independently representable; fewer independent vertices do not disprove a common-grid optimum. Union timestamps, common knots and total vertices are distinct costs.

## Independent audits

The original pair auditor checks error on merged breakpoints and exact zero sets and their complementary intervals. A separate rational reference remains available. The multi-curve auditor checks each protected pair over the full domain. Search success is never used as a validity certificate.

The byte auditor is a second implementation: verify every retained source index and coordinate bit, including signed zero. Since output bends belong to the original grid, original and simplified differences are affine on every original interval. Their complete signs agree **if and only if** endpoint signs agree and, when endpoint signs differ, roots agree exactly. For endpoint differences `(u,v)` and `(s,t)`, test `u(t−s)=s(v−u)` by rational cross multiplication. Equal zero endpoints imply a zero interval; one zero endpoint is fixed by its sign check. Absolute error of an affine difference attains its maximum at an endpoint. These finite conditions therefore cover the continuous domain.

Identity is accepted only after bitwise source checks. Audit interruption is explicitly unknown. Successful parsing is not geometric validation. These mathematical arguments, independent implementations and finite tests are not proof-assistant formalization. A valid output audit does not establish global optimality.

## Common-grid solvers

Every feasible shortcut `i → j` satisfies shape and relation constraints throughout its closed span. Concatenation at unchanged original samples is safe. The DAG containing **all** feasible shortcuts has a path for every valid common subsequence; shortest path minimizes common knots. The original path supplies an incumbent.

The original scanner visits interior samples for each shortcut: cubic worst-case arithmetic work. The exact sweep maintains intersections of slope intervals imposed by vertical-error bands while advancing each fixed start. Relation prefixes classify signs/zero components and exact roots enforce crossings. Online topological relaxation avoids storing the graph: `O(n²)` arithmetic operations and `O(n)` working items. Rational bit growth, object size and the final audit are separate costs. Floating-point filtering decides only certified comparisons and falls back to rational arithmetic when uncertain.

No rule assumes that a rejected endpoint makes every later endpoint impossible. Only an empty shape envelope justifies that pruning. `anchor`, `local`, `release` and bounded `corridor` are feasible heuristics; a restricted graph optimum is not unrestricted optimality. The strict pair API retains its anchor default; request `exact_sweep` for global search.

## Ordered event windows: a separate contract

For two curves on a common output grid, `event_window_ordered` replaces exact crossing times by an explicit displacement limit delta. Input zeros must be absent or isolated internal crossings. Zero sample vertices are allowed when neighboring nonzero signs differ. Contacts, zero intervals and endpoint zeros trigger an explicit whole-input strict fallback. Output crossings have the same count, directions and order, and the kth output root is within delta of the kth original root. Output contacts, overlaps and merged roots are forbidden. Initial/final signs match.

Why can windows overlap? Remove zero samples from the original difference sign sequence. Each crossing contributes one sign change. An output's nonzero signs form a subsequence and cannot increase sign changes. Between consecutive retained nonzero vertices, the output has zero or one crossing; the original has at least that many, with matching parity. If the total count is unchanged, each interval has zero deficit. Any crossing is uniquely assigned to that original interval. A retained zero vertex fixes its event exactly; successive zero output vertices would create a forbidden overlap. This reasoning does not require separated windows or distance from domain boundaries.

Complete edge conditions:

| Endpoint differences | Required original span |
|---|---|
| Nonzero, same sign | That strict sign throughout |
| Exactly one zero | Only that endpoint zero; otherwise the other endpoint's sign |
| Both zero | Rejected |
| Opposite signs | Exactly one crossing; exact root displacement within delta |

Together with shape constraints, these conditions are necessary and sufficient for safe concatenation. They give a complete shortcut DAG without adding an event-state dimension. The event auditor independently extracts whole-output zero components and matches crossings in order, without calling the optimizer's predicates. The older restricted window mode requires separated interior windows; on its supported subset the feasible sets agree. Increasing epsilon or delta nests feasible sets, so a **certified** optimum cannot increase. This theorem does not automatically constrain unfinished searches or heuristics.

## Independent-grid point search

Each curve has a complete shape-feasible DAG. Ignoring relations yields an additive shortest-path lower bound. Candidate segments are checked on every overlap for protected relations. Ordinary conflict-based search (CBS) resolves a conflicting edge pair by excluding either edge, covering every feasible solution.

The witness method specializes established generalized-CBS conflict sets. At a time t where the original requires A>B, choose theta. A edges with values ≤theta conflict with B edges with values ≥theta. Excluding either entire side covers all valid pairs; branches can overlap. Equality uses the complementary strict/non-strict cuts. This is not a new general splitting principle.

Enhanced CBS uses certified shape margins to eliminate globally redundant relations, static components, caches and the same feasible seed improvement. Cardinal/dependency/weighted-dependency heuristics were not implemented; this is not the strongest conceivable CBS. Witness indexing sorts exact edge values at a repeated time and answers threshold cuts by ranges, producing the same forbidden-edge masks as scalar scans. Cache eviction affects speed only. Certification requires completed search or a valid frontier bound meeting the audited incumbent. Search can be exponential.

## Shared-time byte cost

CG05 `shared_events_fixed` pays 13 bytes per used timestamp (index, time, mask) and 8 bytes per retained value. Header H is fixed for one input and includes names, tolerances, relations and fixed-width counts:

\[
B=H+13\left|\bigcup_c I_c\right|+8\sum_c|I_c|.
\]

A larger vertex count can cost fewer bytes by sharing timestamps. Timestamp deduplication and fixed activation costs are established ideas.

**Strong baseline.** Fix other curves and let U be their timestamp union. Curve c pays weight 8 for a vertex in U and 21 elsewhere, including its first point. In the complete shape DAG, allow only edges preserving all protected relations to fixed neighboring outputs; solve the exact weighted shortest path. Accept strict complete-file improvement only after independent auditing and equality of predicted and actual encoding lengths. Best response can add points. A non-improving full sweep proves coordinatewise, not global, optimality. `starts="all"` pays for several seeds and runs one trajectory from the cheapest valid seed.

**Joint candidate.** A state assigns original-index membership constraints. Used/not-used branching on an undecided `(curve,index)` is disjoint and exhaustive. Geometry-valid candidates are only upper bounds: shared activation costs can favor other conflict-free paths. Cost membership branches are necessary even with no conflicts or R empty. Relation components remain coupled by shared time costs.

If constrained independent paths require at least `l_c` points, `8 sum(l_c)+13 max(l_c)` bounds payload. A second bound assigns nonnegative per-curve timestamp prices summing to 13. Any used subset pays at most its real activation cost. Sum exact weighted shortest-path costs and round up: relations were relaxed, and every legal output costs at least that sum. Implementation uses exact integer units of `1/p` byte and three feasible price-transfer rounds. Price updates are a finite bound-strengthening heuristic, not guaranteed improvements. Take the maximum of valid bounds.

The global search bound is the minimum unresolved frontier bound. If interrupted while generating two children, retain the parent's bound until both sides are accounted for. Exhaustive completion or bound equality certifies the **one raw shared-layout objective**, never all encodings or zlib. Incomplete shape graphs never strengthen the lower bound.

**Fast start.** Recursive common chords and audited local blocks give feasible incumbents without full global graphs. Shared block endpoints retain original coordinates, so valid closed blocks concatenate. The hybrid revision preserves a chord incumbent on unfinished blocks and accepts only cheaper audited completed blocks. Forced boundaries restrict the feasible set: block results are upper bounds, not global lower bounds. A separate global endpoint bound can certify a two-endpoint-per-curve result.

Dense exact-integer weighted relaxation uses NumPy batches; sparse cases retain scalar relaxation. Graph, state and cache sizes are bounded. A stopping repair immediately returns when an independently audited incumbent reaches a global bound. The earlier run and complete same-cohort rerun are both preserved.

## Actual file selection

`compress_bytes` spends its budget constructing, encoding, decoding and independently auditing candidates and applicable CG04/CG05 layouts. Every format has the same optional CGZ1/zlib-9 wrapper. It chooses only among actually completed files. Untested layouts are not free candidates. The saved 8 × 8192 temperature run expired before reaching a smaller original layout: the portfolio neither certifies compressed optimality nor universally beats a separately measured best original reference.

See [related work](related-work.md) for established mechanisms, and [experiments](experiments.md) for actual costs and negative outcomes.
