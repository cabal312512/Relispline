"""Strict shortcut feasibility and established simplification methods.

The auditor deliberately uses a different implementation. Fast error decisions
use outward-rounded float64 interval arithmetic, with exact rational fallback.
"""
from __future__ import annotations

from fractions import Fraction
import heapq
import numbers

import numpy as np


def validate_input(x, a, b, epsilon, max_knots=None):
    arrays = []
    for name, values in (("x", x), ("a", a), ("b", b)):
        # Inspect scalar types before NumPy can silently round a mixed int/
        # float list or turn booleans into integers.
        try:
            scalars = list(values)
        except TypeError as exc:
            raise ValueError(f"{name} must be a one-dimensional numeric array") from exc
        for v in scalars:
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, numbers.Real):
                raise ValueError(f"{name} must contain real numeric scalars, not booleans")
            try:
                f = float(v)
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"{name} contains a value outside finite float64 range") from exc
            if not np.isfinite(f):
                raise ValueError(f"{name} must contain only finite float64 numbers")
            if isinstance(v, numbers.Integral) and int(v) != int(f):
                raise ValueError(f"{name} contains integers not exactly representable as float64")
            if isinstance(v, Fraction) and v != Fraction(f):
                raise ValueError(f"{name} contains rationals not exactly representable as float64")
            if isinstance(v, np.floating) and v != type(v)(f):
                raise ValueError(f"{name} contains values not exactly representable as float64")
        raw = np.asarray(scalars)
        if raw.ndim != 1 or raw.dtype.kind not in "iuf":
            raise ValueError(f"{name} must be a one-dimensional numeric array")
        with np.errstate(over="ignore", invalid="ignore"):
            arr = np.asarray(raw, dtype=np.float64)
        if not np.all(np.isfinite(arr)):
            raise ValueError(f"{name} must contain only finite float64 numbers")
        if raw.dtype.kind in "iu" and any(int(v) != int(w) for v, w in zip(raw, arr)):
            raise ValueError(f"{name} contains integers not exactly representable as float64")
        arrays.append(arr)
    x, a, b = arrays
    if len(x) < 2 or len(x) != len(a) or len(x) != len(b):
        raise ValueError("x, a, b must have the same length, at least 2")
    if not np.all(x[1:] > x[:-1]):
        raise ValueError("x must be strictly increasing; no sorting or merging is performed")
    if isinstance(epsilon, (bool, str)) or not isinstance(epsilon, numbers.Real):
        raise ValueError("epsilon must be a finite nonnegative number")
    try:
        epsilon_float = float(epsilon)
    except (ValueError, OverflowError) as exc:
        raise ValueError("epsilon must be finite and nonnegative") from exc
    if not np.isfinite(epsilon_float) or epsilon_float < 0:
        raise ValueError("epsilon must be finite and nonnegative")
    if isinstance(epsilon, Fraction) and epsilon != Fraction(epsilon_float):
        raise ValueError("epsilon rational must be exactly representable as float64")
    if isinstance(epsilon, numbers.Integral) and int(epsilon) != int(epsilon_float):
        raise ValueError("epsilon integer must be exactly representable as float64")
    if isinstance(epsilon, np.floating) and epsilon != type(epsilon)(epsilon_float):
        raise ValueError("epsilon must be exactly representable as float64")
    if max_knots is not None and (isinstance(max_knots, (bool, np.bool_)) or
                                 not isinstance(max_knots, numbers.Integral) or max_knots < 2):
        raise ValueError("max_knots must be an integer of at least 2")
    return x, a, b, epsilon_float


def _down(v):
    return np.nextafter(v, -np.inf)


def _up(v):
    return np.nextafter(v, np.inf)


class EdgeOracle:
    """One-sided conservative interval filter plus exact decisions near bounds.

    Relations use sign-count prefixes and exact cross multiplication of roots;
    no assumed monotonicity in the shortcut endpoint. No epsilon is applied to
    a sign or crossing position.
    """
    def __init__(self, x, a, b, epsilon):
        self.x, self.a, self.b = x, a, b
        self.n = len(x)
        self.epsilon = epsilon
        self.s = (a > b).astype(np.int8) - (a < b).astype(np.int8)
        self.prefix = {s: np.r_[0, np.cumsum(self.s == s)] for s in (-1, 0, 1)}
        self.crossings = np.flatnonzero(self.s[:-1] * self.s[1:] == -1)
        self.zeros = np.flatnonzero(self.s == 0)
        self.change = np.r_[0, np.cumsum(self.s[:-1] != self.s[1:])]
        self._fractions = {}
        self._cache = {}
        self.calls = 0
        self.exact_error_points = 0

    def frac(self, name, k):
        key = (name, k)
        if key not in self._fractions:
            if name == "d":
                self._fractions[key] = self.frac("a", k) - self.frac("b", k)
            else:
                self._fractions[key] = Fraction(float(getattr(self, name)[k]))
        return self._fractions[key]

    def root(self, i, j):
        di, dj = self.frac("d", i), self.frac("d", j)
        return (di * self.frac("x", j) - dj * self.frac("x", i)) / (di - dj)

    def relation(self, i, j):
        si, sj = int(self.s[i]), int(self.s[j])
        if si == sj:
            return self.prefix[si][j + 1] - self.prefix[si][i] == j - i + 1
        if si == 0 or sj == 0:
            other = sj if si == 0 else si
            return self.prefix[other][j + 1] - self.prefix[other][i] == j - i
        zcount = int(self.prefix[0][j + 1] - self.prefix[0][i])
        changes = int(self.change[j] - self.change[i])
        if zcount == 0 and changes == 1:
            k = int(self.crossings[np.searchsorted(self.crossings, i)])
            return self.root(i, j) == self.root(k, k + 1)
        if zcount == 1 and changes == 2:
            k = int(self.zeros[np.searchsorted(self.zeros, i)])
            return self.root(i, j) == self.frac("x", k)
        return False

    def _exact_error(self, i, j, ks):
        xi, xj = self.frac("x", i), self.frac("x", j)
        eps = Fraction(self.epsilon)
        for k in ks:
            k = int(k)
            self.exact_error_points += 1
            t = (self.frac("x", k) - xi) / (xj - xi)
            for name in ("a", "b"):
                yi, yj = self.frac(name, i), self.frac(name, j)
                if abs(yi + t * (yj - yi) - self.frac(name, k)) > eps:
                    return False
        return True

    def error_ok(self, i, j):
        if j <= i + 1:
            return True
        xs = self.x[i + 1:j]
        # IEEE-754 basic arithmetic is rounded; one nextafter encloses each
        # exact operation. Any unbounded/degenerate interval falls back.
        with np.errstate(over="ignore", invalid="ignore", divide="ignore", under="ignore"):
            den = self.x[j] - self.x[i]
            dlo, dhi = _down(den), _up(den)
            if not np.isfinite(dhi) or dlo <= 0:
                return self._exact_error(i, j, range(i + 1, j))
            num = xs - self.x[i]
            tl = np.maximum(0.0, _down(_down(num) / dhi))
            th = np.minimum(1.0, _up(_up(num) / dlo))
            ambiguous = np.zeros(len(xs), dtype=bool)
            for y in (self.a, self.b):
                if y[i] == y[j] and np.all(y[i + 1:j] == y[i]):
                    continue
                dy = y[j] - y[i]
                yl, yh = _down(dy), _up(dy)
                p = np.array([tl * yl, tl * yh, th * yl, th * yh])
                lo = _down(_down(y[i] + _down(np.min(p, axis=0))) - y[i + 1:j])
                hi = _up(_up(y[i] + _up(np.max(p, axis=0))) - y[i + 1:j])
                if not np.all(np.isfinite(lo)) or not np.all(np.isfinite(hi)):
                    return self._exact_error(i, j, range(i + 1, j))
                upper = np.maximum(np.abs(lo), np.abs(hi))
                lower = np.where((lo <= 0) & (hi >= 0), 0, np.minimum(np.abs(lo), np.abs(hi)))
                if np.any(lower > self.epsilon):
                    return False
                ambiguous |= upper > self.epsilon
            if np.any(ambiguous):
                return self._exact_error(i, j, np.flatnonzero(ambiguous) + i + 1)
        return True

    def feasible(self, i, j):
        key = (int(i), int(j))
        if key not in self._cache:
            self.calls += 1
            self._cache[key] = bool(j == i + 1 or (self.relation(i, j) and self.error_ok(i, j)))
        return self._cache[key]


def event_anchors(o):
    keep = {0, o.n - 1}
    for k in o.crossings:
        keep.update((int(k), int(k + 1)))
    # Zero/nonzero boundaries preserve contacts, overlap boundaries and a
    # nonzero witness between separate zero components.
    for k in np.flatnonzero((o.s[:-1] == 0) != (o.s[1:] == 0)):
        keep.update((int(k), int(k + 1)))
    return sorted(keep)


def _split_index(o, i, j):
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        t = (o.x[i + 1:j] - o.x[i]) / (o.x[j] - o.x[i])
        err = np.maximum(np.abs(o.a[i] * (1-t) + o.a[j]*t - o.a[i+1:j]),
                         np.abs(o.b[i] * (1-t) + o.b[j]*t - o.b[i+1:j]))
    if not len(err) or not np.all(np.isfinite(err)):
        return (i + j) // 2
    return i + 1 + int(np.argmax(err))


def anchor_indices(o):
    keep = set(event_anchors(o))
    s = sorted(keep)
    stack = list(zip(s[:-1], s[1:]))
    while stack:
        i, j = stack.pop()
        if o.feasible(i, j):
            continue
        k = _split_index(o, i, j)
        keep.add(k)
        stack.extend(((i, k), (k, j)))
    return sorted(keep)


def local_indices(o, initial=None):
    s = list(range(o.n)) if initial is None else list(initial)
    left = {s[k]: s[k-1] for k in range(1, len(s))}
    right = {s[k]: s[k+1] for k in range(len(s)-1)}
    live = set(s)
    versions = {k: 0 for k in s}
    heap = []

    def push(k):
        if k not in left or k not in right or k not in live:
            return
        i, j = left[k], right[k]
        versions[k] += 1
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            t = (o.x[k] - o.x[i]) / (o.x[j] - o.x[i])
            score = max(abs(o.a[i]*(1-t) + o.a[j]*t-o.a[k]),
                        abs(o.b[i]*(1-t) + o.b[j]*t-o.b[k]))
        score = float(score) if np.isfinite(score) else float("inf")
        heapq.heappush(heap, (score, k, versions[k]))

    for k in s[1:-1]:
        push(k)
    while heap:
        _, k, version = heapq.heappop(heap)
        if k not in live or versions[k] != version:
            continue
        i, j = left[k], right[k]
        if not o.feasible(i, j):
            continue
        live.remove(k)
        right[i], left[j] = j, i
        push(i)
        push(j)
    return sorted(live)


def exact_indices(o):
    if o.n > 128:
        raise ValueError("exact method is limited to n <= 128 (complete shortcut graph)")
    cost = [o.n + 1] * o.n
    parent = [-1] * o.n
    cost[0] = 1
    for j in range(1, o.n):
        for i in range(j):
            # Cost pruning is valid and does not assume endpoint monotonicity.
            if cost[i] + 1 < cost[j] and o.feasible(i, j):
                cost[j], parent[j] = cost[i] + 1, i
    s, k = [], o.n - 1
    while k >= 0:
        s.append(k)
        k = parent[k]
    return s[::-1]


def release_indices(o):
    """Candidate 1: release anchors only through validated local removals."""
    return local_indices(o, anchor_indices(o))


def corridor_indices(o, width=4):
    """Candidate 2: sparse shortcut DAG with two feasible baseline paths.

    All original nodes remain available. Retain adjacent edges, up to `width`
    next original-index edges, and each edge in the anchor/local paths. This
    graph contains both baselines, but may omit other feasible shortcuts.
    Its shortest path is therefore NOT a global optimality certificate.
    """
    anchor, local = anchor_indices(o), local_indices(o)
    incoming = [set(range(max(0, j-width), j)) for j in range(o.n)]
    for path in (anchor, local):
        for i, j in zip(path[:-1], path[1:]):
            incoming[j].add(i)
    cost, parent = [o.n+1]*o.n, [-1]*o.n
    cost[0] = 1
    for j in range(1, o.n):
        for i in sorted(incoming[j], key=lambda i: (cost[i], i)):
            if cost[i]+1 < cost[j] and o.feasible(i,j):
                cost[j], parent[j] = cost[i]+1, i
    path, k = [], o.n-1
    while k >= 0:
        path.append(k)
        k = parent[k]
    return path[::-1]


METHODS = ("auto", "anchor", "local", "exact", "release", "corridor", "exact_sweep")


def compute_indices(x, a, b, epsilon, method="auto"):
    x, a, b, epsilon = validate_input(x, a, b, epsilon)
    if method == "exact_sweep":
        from .sweep import solve_sweep
        return solve_sweep(x,a,b,epsilon)["indices"]
    o = EdgeOracle(x, a, b, epsilon)
    if method in ("auto", "anchor"):
        return anchor_indices(o)
    if method == "local":
        return local_indices(o)
    if method == "exact":
        return exact_indices(o)
    if method == "release":
        return release_indices(o)
    if method == "corridor":
        return corridor_indices(o)
    raise ValueError(f"unknown method {method!r}; choose from {', '.join(METHODS)}")
