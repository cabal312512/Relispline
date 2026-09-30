# Using Relispline

| Entry point | Model and objective | Default |
|---|---|---|
| `simplify_pair(x,a,b,epsilon=...)` | Common original grid, common knots | Strict anchor heuristic |
| `simplify_pair(...,method="exact_sweep")` | Same contract, global minimum when complete | Filtered exact sweep |
| `simplify_pair(...,mode="event_window_ordered",delta=...)` | Common grid, bounded ordered root displacement | Exact sweep |
| `simplify_many(x,series,epsilon=...)` | 2–8 independent grids, total vertices | Strict witness search |
| `simplify_bytes(x,series,epsilon=...)` | Strict independent grids, CG05 shared bytes | Research best response, 5 s |
| `compress_bytes(x,series,epsilon=...)` | Actually encoded and audited file | Fast portfolio, zlib |

`series` is a name-to-values dictionary or a sequence of columns with explicit `names`. Times are shared, finite and strictly increasing; values are finite. Dates, sorting, missing values and resampling are never guessed. Scalar epsilon applies to every column; a list gives per-column tolerances. `relations="all"` protects all pairs; a list of zero-based index pairs selects a subset.

## Decode and audit

```python
from relispline import compress_bytes, audit_bytes
from relispline.byte_codec import decode_bytes, unwrap_zlib
x = [0, 1, 2, 3]
ys = {"A": [0, 1, 2, 3], "B": [2, 3, 4, 5]}
blob, report = compress_bytes(x, ys, epsilon=0, mode="research", time_limit=5)
assert blob is not None
decoded = decode_bytes(unwrap_zlib(blob))
assert audit_bytes({"x": x, "series": ys}, decoded, epsilon=0)["valid"]
```

Supply the original input and your own epsilon/relations to the auditor. `transport="none"` produces raw bytes; `layout="shared_events_fixed"` restricts the product to that layout. `simplify_bytes(...,method="joint")` enables experimental joint search. `starts="all"` selects among paid seeds and runs one best-response trajectory, not every seed to convergence.

## CLI examples

Run with the Python in your project environment:

```sh
python -m relispline compress-many examples/staggered.csv --columns A B C D --epsilon 0 --out out/points.json --binary-out out/points.cg04
python -m relispline audit-many examples/staggered.csv out/points.cg04 --columns A B C D --epsilon 0
python -m relispline compress examples/ordered.csv --epsilon .5 --mode event_window_ordered --delta 3 --out out/events.json
python -m relispline audit examples/ordered.csv out/events.json --epsilon .5 --mode event_window_ordered --delta 3
python -m relispline window-sweep examples/ordered.csv --epsilon .5 --deltas 0 .125 1.5 2 3 --out out/sweep.json
python -m relispline demo --out out/pair.html
```

Existing files need `--force`. The restricted `event_window` remains available. Ordered mode supports overlapping windows; contacts, overlap intervals and endpoint zeros still cause explicit strict fallback. Timeouts never silently change the contract. Delta sweeps evaluate only listed values.

## Status and budgets

- `validity` / `audit_status`: full-domain audit outcome; interruption is unknown.
- `optimal` / `optimality`: objective-specific global certification. Local convergence, valid geometry and decoding do not suffice.
- `lower_bound`, `upper_bound`, `bound_units`: common knots, total vertices or full raw bytes; never interchange them.
- `compress_bytes` always reports a finite completed-candidate selection, not global compressed optimality.

CLI: 0 success, 1 invalid audited output, 2 input/usage error, 3 unresolved requested computation. Point/search commands can save valid geometry and return 3 for unknown optimality. The byte product returns 0 for an actually audited file without claiming optimality; inspect its report.

Time budgets are cooperative; bounded operations can overshoot. Older point/event search limits exclude their mandatory final audit; byte solver/product budgets include their specified audit stages. Research supervisors imposed separate hard process-tree caps. Direct APIs do not launch an external timeout supervisor.

The loopback UI is for local comparisons, not unattended large queues. Its [standalone example](../examples/index.html) works offline and contains only attributed development data. Keep the service on its default loopback interface.
