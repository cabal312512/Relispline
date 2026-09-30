"""Independent reference LTTB and shared-index fixed-budget comparisons.

Reimplemented from the algorithm description; upstream flot uses the same
floor bucket boundaries and first-maximum tie rule. See NOVELTY.md.
"""
from __future__ import annotations
from math import floor
import numbers
import numpy as np


def _count(n, count):
    if isinstance(count, (bool, np.bool_)) or not isinstance(count, numbers.Integral) or not 2 <= count <= n:
        raise ValueError("count must be an integer between 2 and n")


def lttb_indices(x, y, count):
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    if x.ndim != 1 or y.ndim != 1 or n != len(y) or not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)) or not np.all(x[1:] > x[:-1]):
        raise ValueError("LTTB requires equal finite arrays and strictly increasing x")
    _count(n, count)
    if count == 2:
        return [0, n-1]
    if count == n:
        return list(range(n))
    step, anchor = (n-2)/(count-2), 0
    selected = [0]
    for bucket in range(count-2):
        lo = floor((bucket+1)*step)+1
        hi = min(floor((bucket+2)*step)+1, n)
        avg_x, avg_y = np.mean(x[lo:hi]), np.mean(y[lo:hi])
        start = floor(bucket*step)+1
        stop = min(floor((bucket+1)*step)+1, n-1)
        area = np.abs((x[anchor]-avg_x)*(y[start:stop]-y[anchor])
                      -(x[anchor]-x[start:stop])*(avg_y-y[anchor]))
        anchor = start + int(np.argmax(area))
        selected.append(anchor)
    return selected + [n-1]


def uniform_indices(n, count):
    _count(n, count)
    return np.linspace(0, n-1, count, dtype=int).tolist()


def union_lttb_indices(x, a, b, total_vertices):
    """A conservative union budget: each input LTTB gets floor((K+2)/2).

    Endpoints overlap so union <= K=floor(total_vertices/2). Does not assume
    union cardinality is monotone in the individual LTTB target.
    """
    if isinstance(total_vertices, bool) or not isinstance(total_vertices, numbers.Integral) or total_vertices < 4:
        raise ValueError("total_vertices must be an integer of at least 4")
    k = min(len(x), total_vertices // 2)
    count = min(len(x), (k + 2) // 2)
    return sorted(set(lttb_indices(x, a, count)) | set(lttb_indices(x, b, count)))
