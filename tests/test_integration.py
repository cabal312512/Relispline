"""Independent audits of optimizer decisions, including interval-bound edges."""

from itertools import combinations
import math
import random

import numpy as np
import pytest

from relispline import simplify_pair
from relispline.audit import audit_pair, audit_pair_reference
from relispline.core import METHODS, EdgeOracle, compute_indices, validate_input


def _data(x, a, b):
    return {"x": x, "a": a, "b": b}


def _selected(data, indices):
    return {name: [array[i] for i in indices] for name, array in data.items()}


def _edge_reference(data, i, j, epsilon):
    original = {name: array[i:j + 1] for name, array in data.items()}
    simplified = {name: [array[i], array[j]] for name, array in data.items()}
    return audit_pair_reference(original, simplified, epsilon=epsilon)


@pytest.mark.parametrize("seed", range(12))
def test_every_shortcut_against_standalone_reference(seed):
    rng = random.Random(772019 + seed)
    n = 7
    x = [0.0]
    for _ in range(n - 1):
        x.append(x[-1] + rng.randrange(1, 12) / 8)
    a = [rng.randrange(-10, 11) / 8 for _ in x]
    b = [rng.randrange(-10, 11) / 8 for _ in x]
    if seed % 3 == 0:
        b = [v + rng.randrange(1, 10) / 8 for v in a]
    data = _data(x, a, b)
    for epsilon in (0.0, 0.125, 0.75, 3.0):
        oracle = EdgeOracle(*validate_input(x, a, b, epsilon))
        for j in range(1, n):
            for i in range(j):
                result = _edge_reference(data, i, j, epsilon)
                assert oracle.relation(i, j) == result["relation_preserved"], (seed, i, j)
                assert oracle.error_ok(i, j) == result["error_within_bound"], (seed, i, j, epsilon)
                assert oracle.feasible(i, j) == result["valid"], (seed, i, j, epsilon)


@pytest.mark.parametrize("data,epsilons", [
    (_data([0, 1], [0, 0], [0, 0]), (0,)),
    (_data([0, 1, 2, 3, 4], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]), (0, 1)),
    (_data([0, 1, 2, 3, 4], [0, 1, 0, -1, 0], [0, 0, 0, 0, 0]), (0, 2)),
    (_data([0, 1, 2, 3, 4, 5], [0, 1, 0, 0, -1, 0], [0, 0, 0, 0, 0, 0]), (0, 2)),
    (_data([0, math.ulp(0.0), 2 * math.ulp(0.0)], [0, 1, 0], [2, 3, 2]), (0, 1)),
    (_data([-1e308, 0, 1e308], [-1e308, 0, 1e308], [0, 0, 0]), (0, 1e308)),
    (_data([0, 1, 2], [1e308, -1e308, 1e308], [1e308, 1e308, 1e308]), (0, 1e308)),
    (_data([0, 1, 2, 3], [2**50, 2**50 + 0.25, 2**50 - 0.25, 2**50],
           [2**50 + 0.5, 2**50 + 0.75, 2**50 + 0.25, 2**50 + 0.5]), (0, 0.25, 0.5)),
    (_data([0, 1, 2], [-math.ulp(0.0), math.ulp(0.0), -math.ulp(0.0)], [0, 0, 0]),
     (0, math.ulp(0.0), 2 * math.ulp(0.0))),
])
def test_extreme_all_edges_and_complete_outputs(data, epsilons):
    n = len(data["x"])
    for epsilon in epsilons:
        oracle = EdgeOracle(*validate_input(data["x"], data["a"], data["b"], epsilon))
        for j in range(1, n):
            for i in range(j):
                assert oracle.feasible(i, j) == _edge_reference(data, i, j, epsilon)["valid"]
        for method in METHODS:
            indices = compute_indices(data["x"], data["a"], data["b"], epsilon, method)
            simplified = _selected(data, indices)
            assert audit_pair_reference(data, simplified, epsilon=epsilon)["valid"], (method, data, epsilon)
            assert audit_pair(data, simplified, epsilon=epsilon)["common_indices_contract"]


def test_rational_error_threshold_nearest_float_does_not_pass():
    # The exact error is 3/7. Its nearest binary64 representation is smaller.
    data = _data([0, 3, 7], [0, 0, 1], [2, 2, 3])
    lower = float(3 / 7)
    upper = math.nextafter(lower, math.inf)
    for epsilon, expected in ((lower, False), (upper, True)):
        oracle = EdgeOracle(*validate_input(data["x"], data["a"], data["b"], epsilon))
        assert oracle.error_ok(0, 2) is expected
        assert _edge_reference(data, 0, 2, epsilon)["error_within_bound"] is expected
        result = compute_indices(data["x"], data["a"], data["b"], epsilon, "exact")
        assert len(result) == (2 if expected else 3)


@pytest.mark.parametrize("seed,n", [(1901, 6), (1902, 7), (1903, 8), (1904, 9), (1905, 12)])
def test_exact_minimum_against_every_whole_curve_subsequence(seed, n):
    rng = random.Random(seed)
    x = list(range(n))
    a = [rng.randrange(-3, 4) for _ in x]
    b = [v + rng.randrange(1, 4) for v in a] if n % 2 else [rng.randrange(-3, 4) for _ in x]
    data = _data(x, a, b)
    epsilon = 1.25
    best = n
    checked = 0
    # Every subsequence is audited as a complete pair, not via optimizer edges.
    for count in range(n - 1):
        for middle in combinations(range(1, n - 1), count):
            indices = [0, *middle, n - 1]
            report = audit_pair_reference(data, _selected(data, indices), epsilon=epsilon)
            checked += 1
            if report["valid"]:
                best = min(best, len(indices))
    assert checked == 2 ** (n - 2)
    indices = compute_indices(x, a, b, epsilon, "exact")
    assert len(indices) == best
    assert audit_pair_reference(data, _selected(data, indices), epsilon=epsilon)["valid"]


@pytest.mark.parametrize("component", ["x", "a", "b"])
def test_mixed_python_integer_and_float_cannot_lose_source_value(component):
    data = _data([0, 1, 2], [0, 0, 0], [1, 1, 1])
    data[component] = [0, 2**53 + 1, float(2**54)]
    with pytest.raises(ValueError):
        compute_indices(data["x"], data["a"], data["b"], 1.0, "exact")


@pytest.mark.parametrize("seed", range(12))
def test_candidate_outputs_and_retained_path_cardinality(seed):
    rng = np.random.default_rng(513810 + seed)
    n = 30
    x = np.cumsum(rng.integers(1, 5, n)).astype(float)
    a = rng.integers(-3, 4, n).astype(float)
    b = a + rng.integers(1, 5, n) if seed % 2 else rng.integers(-3, 4, n).astype(float)
    data = _data(x, a, b)
    epsilon = 0.75 if seed % 3 else 2.0
    results = {method: compute_indices(x, a, b, epsilon, method)
               for method in ("anchor", "local", "release", "corridor")}
    for method, indices in results.items():
        assert audit_pair_reference(data, _selected(data, indices), epsilon=epsilon)["valid"], method
    assert len(results["release"]) <= len(results["anchor"])
    assert len(results["corridor"]) <= min(len(results["anchor"]), len(results["local"]))


def test_public_budget_does_not_turn_heuristic_failure_into_infeasibility():
    data = ([0, 1, 2], [-1, 0, 1], [0, 0, 0])
    anchor = simplify_pair(*data, epsilon=0, method="anchor", max_knots=2)
    exact = simplify_pair(*data, epsilon=0, method="exact", max_knots=2)
    assert anchor["audit"]["valid"] and exact["audit"]["valid"]
    assert anchor["budget_status"] == "not_met_by_method"
    assert anchor["budget_met"] is False and anchor["optimal"] is False
    assert exact["budget_status"] == "met"
    assert exact["budget_met"] is True and exact["optimal"] is True
    assert exact["knot_count"] == 2 and exact["vertex_count"] == 4
    impossible = simplify_pair([0, 1, 2], [0, 1, 0], [2, 3, 2], epsilon=0, method="exact", max_knots=2)
    assert impossible["budget_status"] == "infeasible"
    assert impossible["audit"]["valid"] and impossible["knot_count"] == 3


def test_public_auto_scales_beyond_exact_guard_without_claiming_optimality():
    result = simplify_pair(np.arange(129), np.zeros(129), np.ones(129), epsilon=0)
    assert result["knot_count"] == 2
    assert result["method"] == "anchor" and result["optimal"] is False
    assert result["audit"]["valid"]


def test_integer_epsilon_cannot_round_up_and_expand_the_error_contract():
    with pytest.raises(ValueError):
        simplify_pair([0, 1, 2], [0, 0, 0], [1, 1, 1], epsilon=2**53 + 3)
