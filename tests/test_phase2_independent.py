"""Phase 2: old continuous-domain oracles remain independent of new kernels."""

from fractions import Fraction as Q
import importlib.util
from itertools import combinations, product
import math
from pathlib import Path
import random

import numpy as np
import pytest

from relispline.audit import audit_pair_reference
from relispline.core import EdgeOracle, validate_input
from relispline.sweep import all_edge_decisions, solve_sweep


_SPEC = importlib.util.spec_from_file_location(
    "phase2_supplied_probe", Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "quadratic_probe.py"
)
PROBE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(PROBE)


def _qdata(data):
    return [tuple(Q.from_float(float(v)) for v in data[name]) for name in ("x", "a", "b")]


def _reference_span(data, epsilon, i, j):
    original = {name: values[i:j + 1] for name, values in data.items()}
    chord = {name: [values[i], values[j]] for name, values in data.items()}
    return audit_pair_reference(original, chord, epsilon=epsilon)


def _probe_decisions(data, epsilon):
    return list(PROBE.sweep_edges(*_qdata(data), Q.from_float(float(epsilon))))


def _assert_edges(data, epsilon, decisions):
    oracle = EdgeOracle(*validate_input(data["x"], data["a"], data["b"], epsilon))
    n = len(data["x"])
    assert [(i, j) for i, j, _ in decisions] == [(i, j) for i in range(n - 1) for j in range(i + 1, n)]
    for i, j, feasible in decisions:
        reference = _reference_span(data, epsilon, i, j)
        assert feasible == oracle.feasible(i, j) == reference["valid"], (data, epsilon, i, j)


@pytest.mark.parametrize("n", range(2, 7))
def test_supplied_probe_systematic_sign_sequences(n):
    # 1,089 arrays and 13,941 complete span decisions across n=2..6.
    # Unequal magnitudes make root equality stricter than event counts alone.
    x = [i * (i + 1) / 2 for i in range(n)]
    b = [4 * (i % 2) for i in range(n)]
    for signs in product((-1, 0, 1), repeat=n):
        a = [center + sign * (1 + i % 3) for i, (center, sign) in enumerate(zip(b, signs))]
        data = {"x": x, "a": a, "b": b}
        _assert_edges(data, 16, _probe_decisions(data, 16))


def _random_cases():
    rng = random.Random(20261001)
    for case in range(36):
        n = rng.randrange(2, 10)
        x = [0.0]
        for _ in range(n - 1):
            x.append(x[-1] + rng.randrange(1, 8) / 8)
        if case % 3 == 0:
            a = [rng.uniform(-4, 4) for _ in x]
            b = [rng.uniform(-4, 4) for _ in x]
        else:
            a = [rng.randrange(-8, 9) / 4 for _ in x]
            b = [v + rng.randrange(1, 5) / 8 for v in a] if case % 3 == 1 else [rng.randrange(-8, 9) / 4 for _ in x]
        yield {"x": x, "a": a, "b": b}, rng.choice((0.0, 0.125, 0.5, 2.0, 8.0))


@pytest.mark.parametrize("data,epsilon", list(_random_cases()))
def test_supplied_probe_ieee_and_dyadic_random_edges(data, epsilon):
    _assert_edges(data, epsilon, _probe_decisions(data, epsilon))


_TINY = math.ulp(0.0)
_EXTREMES = [
    ({"x": [0, _TINY, 2 * _TINY, 3 * _TINY], "a": [0, 1, 1, 0], "b": [2, 3, 3, 2]}, 1),
    ({"x": [-1e308, 0, 1e308], "a": [-1e308, 0, 1e308], "b": [0, 0, 0]}, 0),
    ({"x": [0, 1, 2], "a": [1e308, -1e308, 1e308], "b": [1e308] * 3}, 1e308),
    ({"x": [0, 1, 2, 3], "a": [-_TINY, _TINY, -_TINY, _TINY], "b": [0] * 4}, 2 * _TINY),
    ({"x": [0, 1, 2], "a": [0, _TINY, 0], "b": [_TINY, 2 * _TINY, _TINY]}, _TINY),
    ({"x": [0, 1, 2], "a": [0, _TINY, 0], "b": [_TINY, 2 * _TINY, _TINY]}, 0),
    ({"x": [0, 1, 2, 3], "a": [2**50, 2**50 + .25, 2**50 - .25, 2**50],
      "b": [2**50 + .5, 2**50 + .75, 2**50 + .25, 2**50 + .5]}, .25),
    ({"x": [0, 3, 7], "a": [0, 0, 1], "b": [2, 2, 3]}, 3 / 7),
    ({"x": [0, 3, 7], "a": [0, 0, 1], "b": [2, 2, 3]}, math.nextafter(3 / 7, math.inf)),
    ({"x": [0, 1, 2, 3], "a": [0, 1, -1, 0], "b": [2, 3, 1, 2]}, 1),
]


@pytest.mark.parametrize("data,epsilon", _EXTREMES)
def test_supplied_probe_extremes_subnormal_and_equal_bounds(data, epsilon):
    _assert_edges(data, epsilon, _probe_decisions(data, epsilon))


def _exhaustive_count(data, epsilon):
    n = len(data["x"])
    best, examined = n, 0
    # Whole output is audited afresh; no optimizer/prototype accepted-edge table.
    for count in range(n - 1):
        for middle in combinations(range(1, n - 1), count):
            indices = [0, *middle, n - 1]
            output = {name: [values[k] for k in indices] for name, values in data.items()}
            result = audit_pair_reference(data, output, epsilon=epsilon)
            if result["valid"]:
                best = min(best, len(indices))
            examined += 1
    assert examined == 2 ** (n - 2)
    return best


@pytest.mark.parametrize("n", range(2, 11))
def test_supplied_probe_shortest_against_whole_output_exhaustion(n):
    rng = random.Random(20460100 + n)
    a = [rng.randrange(-3, 4) for _ in range(n)]
    b = [v + rng.randrange(1, 4) for v in a] if n % 2 else [rng.randrange(-3, 4) for _ in a]
    data = {"x": list(range(n)), "a": a, "b": b}
    epsilon = 1.5
    count, indices = PROBE.shortest(n, iter(_probe_decisions(data, epsilon)))
    assert count == len(indices) == _exhaustive_count(data, epsilon)
    output = {name: [values[k] for k in indices] for name, values in data.items()}
    assert audit_pair_reference(data, output, epsilon=epsilon)["valid"]


@pytest.mark.parametrize("backend", ("fraction", "filtered"))
@pytest.mark.parametrize("n", range(2, 7))
def test_production_sweep_systematic_sign_sequences(n, backend):
    x = [i * (i + 1) / 2 for i in range(n)]
    b = [4 * (i % 2) for i in range(n)]
    for signs in product((-1, 0, 1), repeat=n):
        a = [center + sign * (1 + i % 3) for i, (center, sign) in enumerate(zip(b, signs))]
        data = {"x": x, "a": a, "b": b}
        decisions = list(all_edge_decisions(x, a, b, 16, backend=backend))
        _assert_edges(data, 16, decisions)


@pytest.mark.parametrize("backend", ("fraction", "filtered"))
@pytest.mark.parametrize("data,epsilon", list(_random_cases()) + _EXTREMES)
def test_production_sweep_ieee_dyadic_extreme_edges(data, epsilon, backend):
    decisions = list(all_edge_decisions(data["x"], data["a"], data["b"], epsilon, backend=backend))
    _assert_edges(data, epsilon, decisions)


@pytest.mark.parametrize("backend", ("fraction", "filtered"))
@pytest.mark.parametrize("n", range(2, 11))
def test_production_sweep_shortest_against_whole_output_exhaustion(n, backend):
    rng = random.Random(20460100 + n)
    a = [rng.randrange(-3, 4) for _ in range(n)]
    b = [v + rng.randrange(1, 4) for v in a] if n % 2 else [rng.randrange(-3, 4) for _ in a]
    data = {"x": list(range(n)), "a": a, "b": b}
    epsilon = 1.5
    result = solve_sweep(data["x"], a, b, epsilon, backend=backend)
    assert result["status"] == "complete" and result["optimal"]
    assert len(result["indices"]) == _exhaustive_count(data, epsilon)
    output = {name: [values[k] for k in result["indices"]] for name, values in data.items()}
    assert audit_pair_reference(data, output, epsilon=epsilon)["valid"]
