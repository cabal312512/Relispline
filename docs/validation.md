# Validation and practical limits

Relispline distinguishes three questions: whether an output satisfies its
requested contract, whether a search certifies its stated objective, and
whether an actual encoded file is smaller. A successful result in one category
does not establish the others.

## Independent checks

| Layer | What is checked | Public implementation or example |
|---|---|---|
| Strict pair | Original vertices, continuous error, zero components and complement signs | `relispline/audit.py`; production and separate reference auditors |
| Restricted events | Declared crossing windows and explicit strict fallback | `relispline/event_audit.py` |
| Ordered events | Complete output crossing count, direction, order and displacement | `relispline/ordered_event_audit.py` |
| Independent grids | Every protected pair over the full domain, plus per-curve shape errors | `relispline/many_audit.py` |
| Shared-time bytes | Source indices and binary64 bits, exact interval signs and errors | `relispline/byte_audit.py` |
| Decoded files | Reconstruct data and repeat the independent geometric check | `research/reproduce.py`, CLI `audit-bytes` |

The whole-output auditors do not accept a solver's success flag as proof of
validity. Small references enumerate complete outputs rather than filtering
them through the solver's shortcut predicate. Historical tests include irregular
clocks, tiny gaps, contacts, equality intervals, signed zero, subnormal values,
error equalities and extreme magnitudes. Floating-point filters use exact
fallback when they cannot certify a comparison.

These are mathematical coverage arguments, executable reference checks and
finite regression tests. The implementation is not proof-assistant verified.
The original samples' interpolants are the reference; preservation of an unknown
physical or clinical signal is outside the contract.

## Reading result states

| State or field | Interpretation |
|---|---|
| Valid audit | The represented output satisfies the explicitly supplied contract |
| `optimal` | A completed search or attained valid global bound certifies the specified model and objective |
| `unknown` | A valid incumbent can exist, but global optimality is unresolved |
| `not_met_by_method` | A heuristic did not meet the requested knot cap; this does not prove infeasibility |
| Certified `infeasible` | A valid lower bound exceeds the cap, or a complete exact decision establishes failure |
| Strict fallback | An event-mode request encounters unsupported event types and enforces the strict contract |
| Timeout / not run | Resource-limited or unexecuted work; neither is converted into a favorable result |

Common knots, total independent vertices, raw bytes and transported bytes are
different objectives. A raw CG05 byte certificate does not certify zlib-optimality.
Coordinatewise best-response convergence does not certify a joint optimum.
Changing a window or representation changes the feasible set.

## Cost accounting

Public experiment summaries state whether timing covers solver work only,
the mandatory audit, codec operations or complete workflow. Cooperative solver
deadlines can overrun between checks and exclude separately charged work;
they are not hard real-time guarantees. A process-tree cap has a different scope.

Python allocation peaks and whole-worker resident memory measure different
things. A Windows virtual-environment launcher can have a child process, so
terminating the launcher alone need not stop the computation. The historical
missing background duration remains missing; later supervision cannot reconstruct
it. Protocols and archived ledgers retain attempted, retried and skipped work.

Historical profiling and budget diagnostics use known development inputs.
They explain implementation behavior, not unseen-data performance. Single-machine
times and a finite input collection support bounded comparisons rather than
general speed claims.

## Delivery limits

The 0.5.0/0.5.1 product selects among files actually completed within its finite
portfolio. It can miss a better original layout and can return a larger file
than a separately measured original reference. The known temperature growth
case and EEG scale zero-gain cases remain in [the experiment report](experiments.md#scale-zero-benefits-and-the-file-growth-case).
Audit validity ensures geometry, not file-size improvement.

Fresh representative checks can be run with
`python research/reproduce.py --out out/representative.json`. Their results are
new software checks; they do not replace historical timings or enlarge a cohort.
For privacy and redistribution checks before committing files, run
`python research/check_public_tree.py`.
