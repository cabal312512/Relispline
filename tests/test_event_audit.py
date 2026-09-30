from fractions import Fraction as Q
from itertools import combinations, product
import json
import math

import pytest

from relispline.audit import audit_pair, audit_pair_reference
from relispline.event_audit import audit_event_window, classify_event_input


def _data(a, x=None):
    return {"x": list(range(len(a))) if x is None else x, "a": a, "b": [0] * len(a)}


def _select(data, indices):
    return {name: [values[i] for i in indices] for name, values in data.items()}


def test_window_allows_exact_bound_shift_but_strict_does_not():
    data = _data([-3, 0, 5])
    output = _select(data, [0, 2])
    result = audit_event_window(data, output, epsilon=1, delta=.25)
    assert result["valid"] and result["effective_mode"] == "event_window"
    assert result["relation_contract_valid"] and result["relation_valid"]
    assert not result["strict_relation_preserved"]
    assert result["outside_moved_intervals_valid"]
    assert result["event_matches"][0]["original_x_exact"] == "1"
    assert result["event_matches"][0]["simplified_x_exact"] == "3/4"
    assert result["event_matches"][0]["displacement_exact"] == "-1/4"
    assert result["max_crossing_displacement_exact"] == "1/4"
    assert result["witness"] is None
    too_small = audit_event_window(data, output, epsilon=1, delta=math.nextafter(.25, 0))
    assert not too_small["valid"] and too_small["witness"]["kind"] == "event_displacement"


def test_shape_error_is_separate_from_the_event_budget():
    data = _data([-3, 0, 5])
    result = audit_event_window(data, _select(data, [0, 2]), epsilon=.5, delta=.25)
    assert result["relation_contract_valid"] and not result["error_within_bound"]
    assert result["witness"]["kind"] == "error"
    assert result["witness"]["error_exact"] == "1"


@pytest.mark.parametrize("values,delta,reason", [
    ([0, 1, 2], .1, "endpoint_zero"),
    ([1, 0, 1], .1, "contact"),
    ([-1, 0, 0, 1], .1, "overlap"),
    ([-1, 1, 1], .5, "window_touches_domain"),
    ([-1, -1, 1, -1, -1], .5, "windows_not_disjoint"),
    ([-1, -1, 1, -1, -1], .6, "windows_not_disjoint"),
    ([-1, 0, 1], 0, "delta_zero"),
])
def test_unsupported_originals_explicitly_fall_back_to_strict(values, delta, reason):
    data = _data(values)
    scope = classify_event_input(data, delta=delta)
    assert not scope["supported"] and reason in scope["fallback_reasons"]
    result = audit_event_window(data, data, epsilon=0, delta=delta)
    assert result["valid"] and result["effective_mode"] == "strict"
    assert result["fallback_to_strict"] and reason in result["fallback_reasons"]
    assert result["effective_delta_exact"] == "0"


def test_strict_fallback_does_not_silently_accept_lost_contact():
    data = _data([1, 0, 1])
    result = audit_event_window(data, _select(data, [0, 2]), epsilon=1, delta=.1)
    assert result["effective_mode"] == "strict" and not result["valid"]


@pytest.mark.parametrize("indices,kind", [([0, 1, 4], "contact"), ([0, 1, 3, 4], "overlap")])
def test_supported_input_cannot_gain_contact_or_overlap(indices, kind):
    data = _data([-1, 0, 1, 0, -1])
    result = audit_event_window(data, _select(data, indices), epsilon=2, delta=.25)
    assert result["event_window_supported"] and not result["valid"]
    assert result["witness"]["kind"] == "unsupported_output_event"
    assert result["witness"]["event"]["kind"] == kind


def test_dropping_two_crossings_cannot_pass_equal_endpoint_signs():
    data = _data([-1, 1, -1])
    result = audit_event_window(data, _select(data, [0, 2]), epsilon=2, delta=.125)
    assert not result["valid"] and result["witness"]["kind"] == "event_count"
    assert result["witness"]["original_count"] == 2


def test_retained_vertex_crossing_is_pinned_and_not_counted_twice():
    data = _data([-2, -1, 0, 1, 2])
    result = audit_event_window(data, _select(data, [0, 2, 4]), epsilon=0, delta=.25)
    assert result["valid"] and len(result["event_matches"]) == 1
    assert result["event_matches"][0]["displacement_exact"] == "0"
    assert len(result["events"]["original"]) == len(result["events"]["simplified"]) == 1


def test_shared_source_vertices_are_part_of_event_contract():
    data = _data([-1, 0, 1])
    independent = {"a": {"x": [0, 2], "y": [-1, 1]}, "b": {"x": [0, 1, 2], "y": [0, 0, 0]}}
    result = audit_event_window(data, independent, epsilon=0, delta=.25)
    assert not result["valid"] and result["witness"]["kind"] == "common_indices"
    altered = {"x": [0, 2], "a": [1, -1], "b": [0, 0]}
    result = audit_event_window(data, altered, epsilon=3, delta=.25)
    assert not result["valid"] and not result["event_directions_preserved"]
    assert result["witness"]["kind"] == "source_vertex"


def test_subnormal_signs_and_rational_shifts_do_not_disappear():
    tiny = math.ulp(0.0)
    data = _data([-tiny, tiny, -tiny])
    result = audit_event_window(data, _select(data, [0, 2]), epsilon=2 * tiny, delta=.125)
    assert not result["valid"] and len(result["events"]["original"]) == 2
    data = _data([-1, Q(1, 10**40), 1])
    result = audit_event_window(data, _select(data, [0, 2]), epsilon=1, delta=Q(1, 10**39))
    assert result["valid"]
    match = result["event_matches"][0]
    assert match["original_x"] == match["simplified_x"] == 1.0
    assert match["displacement_exact"] != "0"
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("data,delta", [(_data([-1, 1]), .25), (_data([1, 2]), 1e300)])
def test_two_point_and_no_crossing_inputs(data, delta):
    result = audit_event_window(data, data, epsilon=0, delta=delta)
    assert result["valid"] and result["event_window_supported"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("delta", [-1, float("nan"), float("inf"), True, "0.1"])
def test_invalid_time_budget(delta):
    with pytest.raises(ValueError, match="delta"):
        audit_event_window(_data([-1, 1]), _data([-1, 1]), epsilon=0, delta=delta)


def _old_window_truth(data, output, epsilon, delta):
    """Test-only alternate global decision via the untouched phase-one profiles."""
    old = audit_pair(data, output, epsilon=epsilon)
    original_events, simple_events = old["events"]["original"], old["events"]["simplified"]
    roots = [Q(event["start_exact"]) for event in original_events if event["kind"].startswith("crossing_")]
    unsupported = any(event["kind"] in ("contact", "overlap") for event in original_events)
    unsupported |= any(r - delta <= data["x"][0] or r + delta >= data["x"][-1] for r in roots)
    unsupported |= any(right - left <= 2 * delta for left, right in zip(roots, roots[1:]))
    if delta == 0 or unsupported:
        return old["valid"] and old["common_indices_contract"]
    if len(original_events) != len(simple_events):
        return False
    events_ok = all(before["kind"] == after["kind"] and
                    abs(Q(before["start_exact"]) - Q(after["start_exact"])) <= delta
                    for before, after in zip(original_events, simple_events))
    return old["error_within_bound"] and old["common_indices_contract"] and events_ok


@pytest.mark.parametrize("n", range(2, 6))
def test_all_sign_arrays_and_all_subsequences_against_old_event_profile(n):
    for signs in product((-1, 0, 1), repeat=n):
        data = _data(list(signs))
        classified = classify_event_input(data, delta=Q(1, 8))
        original = audit_pair(data, data, epsilon=0)
        assert classified["events"] == original["events"]["original"]
        for size in range(n - 1):
            for middle in combinations(range(1, n - 1), size):
                output = _select(data, [0, *middle, n - 1])
                result = audit_event_window(data, output, epsilon=2, delta=Q(1, 8))
                assert result["valid"] == _old_window_truth(data, output, 2, Q(1, 8)), (signs, middle)


def test_zero_delta_equals_unchanged_continuous_reference():
    for signs in product((-1, 0, 1), repeat=5):
        data = _data(list(signs))
        for middle in ([], [1], [2], [1, 3]):
            output = _select(data, [0, *middle, 4])
            result = audit_event_window(data, output, epsilon=1, delta=0)
            reference = audit_pair_reference(data, output, epsilon=1)
            assert result["valid"] == reference["valid"]
            assert result["effective_mode"] == "strict"
