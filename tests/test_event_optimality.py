"""Independent whole-output checks of event-window edge ownership and optima."""

from fractions import Fraction as Q
from itertools import combinations, product
import math
import random

import numpy as np
import pytest

from relispline import simplify_pair
from relispline.audit import audit_pair_reference
from relispline.core import validate_input
from relispline.event_audit import audit_event_window, classify_event_input
from relispline.event_window import WindowRelation, solve_event_window
from relispline.sweep import all_edge_decisions, solve_sweep


def _data(values, x=None, b=None):
    return {"x": list(range(len(values))) if x is None else x, "a": values,
            "b": [0] * len(values) if b is None else b}


def _select(data, indices):
    return {name: [values[i] for i in indices] for name, values in data.items()}


def _all_outputs(data):
    n = len(data["x"])
    for count in range(n - 1):
        for middle in combinations(range(1, n - 1), count):
            indices = [0, *middle, n - 1]
            yield indices, _select(data, indices)


@pytest.mark.parametrize("backend", ("fraction", "filtered"))
@pytest.mark.parametrize("n", range(2, 6))
def test_global_output_audit_equals_each_window_edge_and_composition(n, backend):
    for signs in product((-1, 0, 1), repeat=n):
        data = _data(list(signs))
        epsilon, delta = 2.0, .125
        args = validate_input(data["x"], data["a"], data["b"], epsilon)
        relation = WindowRelation(*args, delta)
        scope = classify_event_input(data, delta=delta)
        assert relation.effective_mode == scope["effective_mode"]
        assert set(relation.fallback_reasons) == set(scope["fallback_reasons"])
        accepted = {}
        for i, j, decision in all_edge_decisions(*args, backend=backend, _relation=relation):
            # Retain EVERY vertex outside this span, keeping the original global
            # windows intact. Reclassifying a short input span would be wrong.
            splice = list(range(i)) + [i, j] + list(range(j + 1, n))
            result = audit_event_window(data, _select(data, splice), epsilon=epsilon, delta=delta)
            assert decision == result["valid"], (signs, i, j, backend)
            assert relation.permits(i, j) == result["relation_contract_valid"]
            accepted[i, j] = decision
        for i in range(n - 1):
            js = np.arange(i + 1, n)
            assert relation.permits_many(i, js).tolist() == [relation.permits(i, int(j)) for j in js]
        # Independent necessity AND sufficiency for complete retained paths.
        for indices, output in _all_outputs(data):
            composed = all(accepted[i, j] for i, j in zip(indices, indices[1:]))
            global_result = audit_event_window(data, output, epsilon=epsilon, delta=delta)
            assert composed == global_result["valid"], (signs, indices, backend)


def _small_cases():
    rng = random.Random(20261009)
    for n in range(2, 9):
        for separated in (False, True):
            x = [0.0]
            for _ in range(n - 1):
                x.append(x[-1] + rng.randrange(1, 8) / 4)
            a = [rng.randrange(-4, 5) / 2 for _ in x]
            b = [v + rng.randrange(1, 5) / 4 for v in a] if separated else [rng.randrange(-4, 5) / 2 for _ in x]
            yield _data(a, x, b), 1.0, .03125
    # A movable vertex crossing and explicit supported/fallback configurations.
    for values, delta in (([-3, 0, 5], .25), ([-3, 0, 5], math.nextafter(.25, 0)),
                          ([-2, -1, 0, 1, 2], .25), ([-1, 0, 1, 0, -1], .125),
                          ([-1, 0, 0, 1], .125), ([1, 0, 1], .125),
                          ([-1, -1, 1, -1, -1], .5), ([0, 1, 2], .1)):
        yield _data(values), 1.0, delta


@pytest.mark.parametrize("backend", ("fraction", "filtered"))
@pytest.mark.parametrize("data,epsilon,delta", list(_small_cases()))
def test_event_exact_equals_exhaustive_optimum_and_lower_bounds(data, epsilon, delta, backend):
    valid_sizes = []
    for indices, output in _all_outputs(data):
        if audit_event_window(data, output, epsilon=epsilon, delta=delta)["valid"]:
            valid_sizes.append(len(indices))
    optimum = min(valid_sizes)
    exact = solve_event_window(data["x"], data["a"], data["b"], epsilon, delta, backend=backend)
    assert exact["optimal"] and exact["status"] == "complete"
    assert len(exact["indices"]) == exact["lower_bound"] == exact["upper_bound"] == optimum
    assert audit_event_window(data, _select(data, exact["indices"]), epsilon=epsilon, delta=delta)["valid"]
    local = solve_event_window(data["x"], data["a"], data["b"], epsilon, delta, method="local")
    assert local["lower_bound"] <= optimum <= local["upper_bound"] == len(local["indices"])
    assert audit_event_window(data, _select(data, local["indices"]), epsilon=epsilon, delta=delta)["valid"]
    if local["optimal"]:
        assert len(local["indices"]) == optimum
    interrupted = solve_event_window(data["x"], data["a"], data["b"], epsilon, delta, time_limit=0)
    assert interrupted["lower_bound"] <= optimum <= interrupted["upper_bound"]
    assert audit_event_window(data, _select(data, interrupted["indices"]), epsilon=epsilon, delta=delta)["valid"]


def test_fixed_error_window_gain_and_zero_delta_strict_equivalence():
    data = _data([-3, 0, 5])
    strict = simplify_pair(data["x"], data["a"], data["b"], epsilon=1, method="exact_sweep")
    window = simplify_pair(data["x"], data["a"], data["b"], epsilon=1, mode="event_window", delta=.25)
    too_small = simplify_pair(data["x"], data["a"], data["b"], epsilon=1, mode="event_window", delta=math.nextafter(.25, 0))
    zero = simplify_pair(data["x"], data["a"], data["b"], epsilon=1, mode="event_window", delta=0)
    assert strict["knot_count"] == too_small["knot_count"] == zero["knot_count"] == 3
    assert window["knot_count"] == 2 and window["audit"]["max_crossing_displacement_exact"] == "1/4"
    assert window["optimal"] and not window["audit"]["strict_relation_preserved"]
    assert zero["effective_mode"] == "strict" and audit_pair_reference(data, zero["simplified"], epsilon=1)["valid"]


@pytest.mark.parametrize("values", [
    [-1, 1, -1, 1], [-1, 0, 1, 0, -1], [-1, 0, 0, 1, -1],
    [1, 0, 1, -1, 0, -1], [0, 1, -1, 0], [0, 0],
])
def test_crossing_count_bound_excludes_contacts_overlaps_and_endpoints(values):
    data = _data(values)
    old_events = classify_event_input(data, delta=.125)["events"]
    k = sum(event["kind"].startswith("crossing_") for event in old_events)
    optimum = len(solve_sweep(data["x"], data["a"], data["b"], 3)["indices"])
    interrupted = solve_event_window(data["x"], data["a"], data["b"], 3, 0, time_limit=0)
    assert max(2, k + 1) <= optimum
    assert interrupted["lower_bound"] <= optimum <= interrupted["upper_bound"]
