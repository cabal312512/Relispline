"""Independent research probe for Relispline's documented strict model.

Not a patch, production implementation, or originality claim. Uses Fraction
arithmetic without floating-point filters. Validates an O(n^2)-arithmetic-operation
shortcut sweep against a separately implemented direct interval checker on small
inputs. Rational bit complexity is additional. No Relispline source is imported.

Run: python quadratic_probe.py --out probe_results.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import random
import time
from fractions import Fraction as Q
from pathlib import Path
from typing import List, Sequence, Tuple


def sign(v: Q) -> int:
    return (v > 0) - (v < 0)


def interp(t: Q, xl: Q, xr: Q, yl: Q, yr: Q) -> Q:
    return yl + (yr - yl) * (t - xl) / (xr - xl)


def direct_edge(x: Sequence[Q], a: Sequence[Q], b: Sequence[Q],
                eps: Q, i: int, j: int) -> bool:
    """Slow reference: shape at vertices; signs on a merged root arrangement."""
    for k in range(i, j + 1):
        for y in (a, b):
            if abs(interp(x[k], x[i], x[j], y[i], y[j]) - y[k]) > eps:
                return False
    di, dj = a[i] - b[i], a[j] - b[j]
    for k in range(i, j):
        left, right = x[k], x[k + 1]
        u, v = a[k] - b[k], a[k + 1] - b[k + 1]
        boundaries = {left, right}
        if u != v:
            r = left - u * (right - left) / (v - u)
            if left < r < right:
                boundaries.add(r)
        if di != dj:
            r = x[i] - di * (x[j] - x[i]) / (dj - di)
            if left < r < right:
                boundaries.add(r)
        ordered = sorted(boundaries)
        probes = ordered + [(p + q) / 2 for p, q in zip(ordered, ordered[1:])]
        for t in probes:
            original = interp(t, left, right, u, v)
            shortcut = interp(t, x[i], x[j], di, dj)
            if sign(original) != sign(shortcut):
                return False
    return True


class RelationIndex:
    """Prefix counts and next-event arrays; O(1) rational operations per query."""
    def __init__(self, x: Sequence[Q], a: Sequence[Q], b: Sequence[Q]):
        self.x = x
        self.d = [p - q for p, q in zip(a, b)]
        n = len(x)
        self.counts = {s: [0] for s in (-1, 0, 1)}
        for d in self.d:
            for s in (-1, 0, 1):
                self.counts[s].append(self.counts[s][-1] + int(sign(d) == s))
        # cross_prefix[j] counts direct sign flips on edges k < j.
        self.cross_prefix = [0] * n
        roots = [None] * n
        for k in range(n - 1):
            crossing = self.d[k] * self.d[k + 1] < 0
            self.cross_prefix[k + 1] = self.cross_prefix[k] + int(crossing)
            if crossing:
                roots[k] = x[k] - self.d[k] * (x[k + 1] - x[k]) / (self.d[k + 1] - self.d[k])
        self.next_root = [None] * n
        self.next_zero = [None] * n
        next_r = next_z = None
        for k in range(n - 1, -1, -1):
            if roots[k] is not None:
                next_r = roots[k]
            if self.d[k] == 0:
                next_z = x[k]
            self.next_root[k] = next_r
            self.next_zero[k] = next_z

    def count(self, s: int, i: int, j: int) -> int:
        return self.counts[s][j + 1] - self.counts[s][i]

    def permits(self, i: int, j: int) -> bool:
        di, dj = self.d[i], self.d[j]
        si, sj = sign(di), sign(dj)
        size = j - i + 1
        zeros = self.count(0, i, j)
        if si == sj:
            # Includes an identically zero shortcut and zero-only original span.
            return self.count(si, i, j) == size
        if si == 0:
            return zeros == 1 and self.count(sj, i, j) == size - 1
        if sj == 0:
            return zeros == 1 and self.count(si, i, j) == size - 1
        # Opposite nonzero endpoints permit precisely one isolated crossing.
        direct_crossings = self.cross_prefix[j] - self.cross_prefix[i]
        if zeros == 0 and direct_crossings == 1:
            root = self.next_root[i]
        elif zeros == 1 and direct_crossings == 0:
            root = self.next_zero[i]
        else:
            return False
        assert root is not None
        return di * (self.x[j] - root) + dj * (root - self.x[i]) == 0


def sweep_edges(x: Sequence[Q], a: Sequence[Q], b: Sequence[Q], eps: Q):
    """Yield all edge decisions, using a slope envelope for each fixed start."""
    rel = RelationIndex(x, a, b)
    for i in range(len(x) - 1):
        lower = [None, None]
        upper = [None, None]
        for j in range(i + 1, len(x)):
            dx = x[j] - x[i]
            ok = True
            for t, y in enumerate((a, b)):
                slope = (y[j] - y[i]) / dx
                if lower[t] is not None and not (lower[t] <= slope <= upper[t]):
                    ok = False
                # Add j only for future endpoints; current interior is i<k<j.
                lo, hi = (y[j] - y[i] - eps) / dx, (y[j] - y[i] + eps) / dx
                lower[t] = lo if lower[t] is None else max(lower[t], lo)
                upper[t] = hi if upper[t] is None else min(upper[t], hi)
            yield i, j, ok and rel.permits(i, j)


def shortest(n: int, edges) -> Tuple[int, List[int]]:
    """Edges are streamed in increasing start index, a topological order."""
    dist, parent = [n + 1] * n, [-1] * n
    dist[0] = 1
    for i, j, feasible in edges:
        if feasible and dist[i] + 1 < dist[j]:
            dist[j], parent[j] = dist[i] + 1, i
    path, j = [], n - 1
    while j != -1:
        path.append(j)
        j = parent[j]
    path.reverse()
    assert path[0] == 0 and path[-1] == n - 1
    return dist[-1], path


def exhaustive_best(n: int, accepted) -> int:
    best = n
    for bits in itertools.product((False, True), repeat=n - 2):
        path = [0] + [i + 1 for i, keep in enumerate(bits) if keep] + [n - 1]
        if len(path) < best and all(accepted[(i, j)] for i, j in zip(path, path[1:])):
            best = len(path)
    return best


def generate(seed: int, random_cases: int):
    # Handwritten zero/overlap/contact/collinear-crossing and broken-shape cases.
    ds = [[-2, -1, 0, 1, 2], [1, 0, 1, 0, 1], [0, 0, 0, 0, 0],
          [-1, 0, 0, 1, 1], [-1, 1, -1, 1, -1], [0, 2, 0, -2, 0],
          [-3, -1, 1, 3, 5], [1, 2, 3, 4, 5]]
    for d in ds:
        for eps in (Q(0), Q(1, 2), Q(10)):
            x = list(map(Q, range(len(d))))
            b = list(map(Q, [0, 2, -1, 3, 0]))
            a = [v + Q(delta) for v, delta in zip(b, d)]
            yield x, a, b, eps
    rng = random.Random(seed)
    for case in range(random_cases):
        n = rng.randint(2, 16)
        x = [Q(0)]
        for _ in range(n - 1):
            x.append(x[-1] + Q(rng.randint(1, 7), rng.choice((1, 2, 4))))
        if case % 5 == 0:
            a = [Q.from_float(rng.uniform(-3, 3)) for _ in range(n)]
            b = [Q.from_float(rng.uniform(-3, 3)) for _ in range(n)]
        elif case % 5 == 1:
            a = [Q(rng.randint(-5, 5), 2) for _ in range(n)]
            b = [v + Q(rng.randint(1, 5), 4) for v in a]
        else:
            a = [Q(rng.randint(-4, 4)) for _ in range(n)]
            b = [Q(rng.randint(-4, 4)) for _ in range(n)]
        eps = rng.choice((Q(0), Q(1, 4), Q(1), Q(4), Q(100)))
        yield x, a, b, eps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('probe_results.json'))
    parser.add_argument('--seed', type=int, default=20260929)
    parser.add_argument('--random-cases', type=int, default=240)
    args = parser.parse_args()
    if args.random_cases < 0:
        parser.error('--random-cases must be nonnegative')
    started = time.perf_counter()
    cases = edge_checks = exhaustive_cases = 0
    for x, a, b, eps in generate(args.seed, args.random_cases):
        fast = list(sweep_edges(x, a, b, eps))
        direct = [(i, j, direct_edge(x, a, b, eps, i, j))
                  for i in range(len(x) - 1) for j in range(i + 1, len(x))]
        assert fast == direct, {'case': cases, 'x': x, 'a': a, 'b': b, 'eps': eps,
                                'mismatches': [(p, q) for p, q in zip(fast, direct) if p != q]}
        cf, path = shortest(len(x), iter(fast))
        cd, _ = shortest(len(x), iter(direct))
        assert cf == cd
        accepted = {(i, j): value for i, j, value in direct}
        assert all(accepted[(i, j)] for i, j in zip(path, path[1:]))
        if len(x) <= 10:
            assert cf == exhaustive_best(len(x), accepted)
            exhaustive_cases += 1
        edge_checks += len(fast)
        cases += 1
    report = {
        'status': 'passed', 'seed': args.seed, 'input_cases': cases,
        'edge_decisions_compared': edge_checks,
        'exhaustive_subsequence_cases': exhaustive_cases,
        'elapsed_seconds': time.perf_counter() - started,
        'scope': 'Independent small-input probe, n<=16; exact Fraction arithmetic.',
        'not_claimed': ['Relispline source or its 137 tests independently verified',
                        'production-grade implementation', 'measured speedup over Relispline',
                        'formal verification', 'novel algorithm or literature priority'],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
