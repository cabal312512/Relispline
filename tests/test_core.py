from fractions import Fraction
from itertools import combinations

import numpy as np
import pytest

from relispline.core import EdgeOracle, compute_indices, validate_input
from relispline.baselines import lttb_indices, uniform_indices, union_lttb_indices


def oracle(x, a, b, eps):
    return EdgeOracle(*validate_input(x, a, b, eps))


def independent_edge(x, a, b, i, j, eps):
    """Test-only exhaustive affine partition, separate from optimized oracle."""
    x, a, b = [[Fraction(float(v)) for v in seq] for seq in (x, a, b)]
    eps = Fraction(float(eps))
    def chord(y, t):
        return y[i] + (y[j]-y[i])*(t-x[i])/(x[j]-x[i])
    roots = {x[k] for k in range(i, j+1)}
    for k in range(i, j):
        d, e = a[k]-b[k], a[k+1]-b[k+1]
        if d*e < 0:
            roots.add(x[k]-d*(x[k+1]-x[k])/(e-d))
    di, dj = a[i]-b[i], a[j]-b[j]
    if di*dj < 0:
        roots.add(x[i]-di*(x[j]-x[i])/(dj-di))
    ordered = sorted(roots)
    points = ordered + [(l+r)/2 for l,r in zip(ordered[:-1],ordered[1:])]
    def sign(v):
        return (v > 0)-(v < 0)
    for t in points:
        k = min(j-1, next((k for k in range(i,j) if x[k] <= t <= x[k+1]), j-1))
        actual = [y[k] + (y[k+1]-y[k])*(t-x[k])/(x[k+1]-x[k]) for y in (a,b)]
        approx = [chord(y,t) for y in (a,b)]
        if sign(actual[0]-actual[1]) != sign(approx[0]-approx[1]):
            return False
        if any(abs(u-v)>eps for u,v in zip(actual,approx)):
            return False
    return True


def test_seed_and_shared_non_crossing():
    from fixtures.lttb_order_counterexample import A, B
    x = np.arange(20)
    assert lttb_indices(x,A,5) == [0,3,9,17,19]
    assert lttb_indices(x,B,5) == [0,6,9,13,19]
    for k in range(2,21):
        shared = uniform_indices(20,k)
        merged = np.linspace(0,19,500)
        assert np.all(np.interp(merged,x[shared],np.array(A)[shared]) < np.interp(merged,x[shared],np.array(B)[shared]))
        union = union_lttb_indices(x,A,B,2*k)
        assert 2*len(union) <= 2*k


@pytest.mark.parametrize("seed", range(8))
def test_all_edges_against_independent_rationals(seed):
    rng = np.random.default_rng(seed)
    n = 9
    x = np.cumsum(rng.integers(1,5,n))
    a, b = rng.integers(-3,4,(2,n))
    for eps in (0,0.5,2,10):
        o = oracle(x,a,b,eps)
        for j in range(1,n):
            for i in range(j):
                assert o.feasible(i,j) == independent_edge(x,a,b,i,j,eps), (seed,i,j,eps)


@pytest.mark.parametrize("seed", range(6))
def test_exact_against_all_subsequences(seed):
    rng = np.random.default_rng(seed+900)
    n = 9
    x = np.arange(n)
    a = rng.integers(-2,3,n)
    b = a + (rng.integers(1,4,n) if seed%2 else rng.integers(-2,3,n))
    eps = 1.5
    exact = compute_indices(x,a,b,eps,"exact")
    optimum = n
    for size in range(n-1):
        found = False
        for middle in combinations(range(1,n-1),size):
            s = (0,)+middle+(n-1,)
            if all(independent_edge(x,a,b,i,j,eps) for i,j in zip(s[:-1],s[1:])):
                optimum = len(s)
                found = True
                break
        if found:
            break
    assert len(exact) == optimum


def test_nonmonotonic_error_and_endpoints():
    o = oracle([0,1,2,3],[0,1,-1,0],[2,3,1,2],1)
    assert o.feasible(0,3)
    assert not o.feasible(0,2)  # a failed endpoint cannot truncate a search
    assert not o.feasible(1,3)  # adding original point 1 increases error to 1.5


def test_collinear_crossing_anchors_are_not_necessary():
    data = ([0,1,2],[-1,0,1],[0,0,0])
    assert compute_indices(*data,0,"anchor") == [0,1,2]
    assert compute_indices(*data,0,"local") == [0,2]
    assert compute_indices(*data,0,"exact") == [0,2]


@pytest.mark.parametrize("data", [
    ([0,1,2],[0,0,0],[0,1,0]),
    ([0,1,2,3],[0,0,0,0],[1,0,0,1]),
    ([0,1,2],[0,0,0],[-1,1,-1]),
    ([0,1,2],[0,0,0],[1e-300,-1e-300,1e-300]),
    ([0,1e-300,2e-300],[1e200]*3,[1e200]*3),
    ([-1e308,0,1e308],[-1e308,0,1e308],[0,0,0]),
])
def test_degenerate_and_extreme_edges(data):
    o = oracle(*data,0)
    for j in range(1,len(data[0])):
        for i in range(j):
            assert o.feasible(i,j) == independent_edge(*data,i,j,0)


@pytest.mark.parametrize("args", [
    ([0,0],[1,2],[2,3],1), ([1,0],[1,2],[2,3],1),
    ([0,float('nan')],[1,2],[2,3],1), ([0,1],[1],[2,3],1),
    ([0,1],[1,2],[2,3],-1), ([0,1],[1,2],[2,3],float('inf')),
    (["0","1"],[1,2],[2,3],1), ([0,1],[1,2],[2,3],True),
    ([0,2**53+1],[1,2],[2,3],1),
])
def test_invalid_input(args):
    with pytest.raises(ValueError):
        compute_indices(*args)


def test_budget_type_and_size_guard():
    for budget in (True,1,2.5,"3"):
        with pytest.raises(ValueError):
            validate_input([0,1],[0,0],[1,1],0,budget)
    with pytest.raises(ValueError, match="128"):
        compute_indices(np.arange(129),np.zeros(129),np.ones(129),0,"exact")
