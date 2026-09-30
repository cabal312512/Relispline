#!/usr/bin/env python3
"""A small counterexample to preserving cross-series order by independent LTTB.

Run with Python 3.10+; no dependencies. This is an independently written LTTB
implementation, not an execution of the tsdownsample package. It demonstrates
one failure case, not a benchmark or a claim of research novelty.

Algorithm reference: https://github.com/sveinn-steinarsson/flot-downsample
All input series use the same x coordinates and piecewise-linear interpolation.
"""
from bisect import bisect_right
from math import floor

A = [11, 18, 10, 1, 12, 14, 1, 9, 7, 14, 14, 0, 3, 1, 16, 3, 18, 20, 12, 6]
B = [13, 21, 14, 5, 13, 17, 2, 10, 9, 16, 17, 1, 6, 3, 17, 5, 20, 21, 15, 10]


def lttb_indices(y: list[int], count: int) -> list[int]:
    """Return selected original indices for uniformly spaced x coordinates."""
    n = len(y)
    if n < 3 or not 3 <= count <= n:
        raise ValueError('Require len(y) >= 3 and 3 <= count <= len(y).')
    if count == n:
        return list(range(n))
    step = (n - 2) / (count - 2)
    chosen = [0]
    anchor = 0
    for bucket in range(count - 2):
        next_lo = floor((bucket + 1) * step) + 1
        next_hi = min(floor((bucket + 2) * step) + 1, n)
        avg_x = sum(range(next_lo, next_hi)) / (next_hi - next_lo)
        avg_y = sum(y[next_lo:next_hi]) / (next_hi - next_lo)
        lo = floor(bucket * step) + 1
        hi = min(floor((bucket + 1) * step) + 1, n - 1)
        def area(i: int) -> float:
            return abs((anchor - avg_x) * (y[i] - y[anchor])
                       - (anchor - i) * (avg_y - y[anchor]))
        anchor = max(range(lo, hi), key=area)
        chosen.append(anchor)
    return chosen + [n - 1]


def interpolate(y: list[int], indices: list[int], x: int) -> float:
    if not indices[0] <= x <= indices[-1]:
        raise ValueError('Interpolation coordinate is outside the data domain.')
    if x == indices[-1]:
        return float(y[indices[-1]])
    k = bisect_right(indices, x) - 1
    left, right = indices[k], indices[k + 1]
    fraction = (x - left) / (right - left)
    return y[left] + fraction * (y[right] - y[left])


def main() -> None:
    assert len(A) == len(B) and all(a < b for a, b in zip(A, B))
    # Because original curves share knots and interpolate linearly, A < B also
    # holds between original sample points, not just at the sample locations.
    ia, ib = lttb_indices(A, 5), lttb_indices(B, 5)
    assert ia == [0, 3, 9, 17, 19]
    assert ib == [0, 6, 9, 13, 19]
    knots = sorted(set(ia) | set(ib))
    differences = [(interpolate(A, ia, x) - interpolate(B, ib, x), x)
                   for x in knots]
    excess, where = max(differences)
    assert excess > 0
    print('Original curves: A < B everywhere (shared knots, linear interpolation).')
    print('Selected indices for A:', ia)
    print('Selected indices for B:', ib)
    print(f'After independent LTTB: at x={where}, '
          f'A={interpolate(A, ia, where):g}, '
          f'B={interpolate(B, ib, where):g}.')
    print(f'Largest invented A-B at the merged knots: {excess:g}.')
    print('This demonstrates a counterexample only; it does not establish novelty.')


if __name__ == '__main__':
    main()
