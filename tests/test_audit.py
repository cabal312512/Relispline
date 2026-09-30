from fractions import Fraction as F
import json
import math
import random

import pytest

from relispline.audit import audit_pair, audit_pair_reference


def selected(data, indices_a, indices_b=None):
    if indices_b is None:
        return {name: [values[i] for i in indices_a] for name, values in data.items()}
    return {name: {"x": [data["x"][i] for i in indices], "y": [data[name][i] for i in indices]}
            for name, indices in (("a", indices_a), ("b", indices_b))}


def test_independent_lttb_seed_is_false_crossing():
    data = {"x": list(range(20)),
            "a": [11, 18, 10, 1, 12, 14, 1, 9, 7, 14, 14, 0, 3, 1, 16, 3, 18, 20, 12, 6],
            "b": [13, 21, 14, 5, 13, 17, 2, 10, 9, 16, 17, 1, 6, 3, 17, 5, 20, 21, 15, 10]}
    simplified = selected(data, [0, 3, 9, 17, 19], [0, 6, 9, 13, 19])
    result = audit_pair(data, simplified, epsilon=100)
    assert result["status"] == "invalid"
    assert result["source_vertices_preserved"]
    assert not result["shared_x"]
    assert result["events"]["original"] == []
    assert result["event_summary"]["fabricated"] >= 2
    assert result["witness"]["kind"] == "relation"
    for indices in ([0, 3, 9, 17, 19], [0, 6, 9, 13, 19]):
        assert audit_pair(data, selected(data, indices), epsilon=100)["relation_preserved"]


def test_crossings_contacts_and_merged_overlap():
    data = {"x": list(range(10)), "a": [-1, 1, 0, 1, 0, 0, 0, -1, 0, -1], "b": [0] * 10}
    result = audit_pair(data, data, epsilon=0)
    events = result["events"]["original"]
    assert result["valid"]
    assert [(e["kind"], e["start_exact"], e["end_exact"]) for e in events] == [
        ("crossing_up", "1/2", "1/2"), ("contact", "2", "2"),
        ("overlap", "4", "6"), ("contact", "8", "8")]
    assert events[2]["left_sign"] == 1 and events[2]["right_sign"] == -1


def test_two_zero_endpoints_do_not_authorize_overlap():
    data = {"x": [0, 1, 2], "a": [0, 1, 0], "b": [0, 0, 0]}
    result = audit_pair(data, selected(data, [0, 2]), epsilon=2)
    assert not result["relation_preserved"]
    assert result["witness"]["x_exact"] == "1"
    assert result["witness"]["original_sign"] == 1
    assert result["event_summary"]["lost"] == 2
    assert result["fabricated_events"][0]["kind"] == "overlap"


def test_moved_crossing_detected_even_when_event_counts_equal():
    data = {"x": [0, 1, 2], "a": [-1, 0, 2], "b": [0, 0, 0]}
    result = audit_pair(data, selected(data, [0, 2]), epsilon=2)
    assert result["status"] == "invalid"
    assert result["event_summary"]["moved"] == 1
    assert result["moved_events"][0]["start_shift_exact"] == "-1/3"


def test_all_interval_error_uses_union_of_breakpoints():
    data = {"x": [0, 2], "a": [0, 0], "b": [2, 2]}
    simple = {"a": {"x": [0, 1, 2], "y": [0, 1, 0]}, "b": {"x": [0, 2], "y": [2, 2]}}
    result = audit_pair(data, simple, epsilon=F(1, 2))
    assert result["max_error"]["a"] == 1
    assert result["error_locations"]["a"] == 1
    assert result["relation_preserved"]
    assert result["witness"]["kind"] == "error"


def test_small_real_gap_is_not_treated_as_zero():
    tiny = math.ulp(0.0)
    data = {"x": [0, 1, 2], "a": [-tiny, tiny, -tiny], "b": [0, 0, 0]}
    result = audit_pair(data, selected(data, [0, 2]), epsilon=tiny * 2)
    assert result["status"] == "invalid"
    assert len(result["events"]["original"]) == 2
    assert all(e["kind"].startswith("crossing") for e in result["lost_events"])


def test_exact_error_boundary_and_binary_float_semantics():
    data = {"x": [0.0, 1.0, 2.0], "a": [0.0, 0.1, 0.0], "b": [1.0, 1.1, 1.0]}
    result = audit_pair(data, selected(data, [0, 2]), epsilon=0.1)
    assert not result["error_within_bound"]  # stored 1.1 - 1 exceeds stored 0.1
    assert result["max_error_exact"]["b"] == str(F.from_float(1.1) - 1)


def test_rational_roots_with_same_float_display_still_differ():
    delta = F(1, 10**40)
    data = {"x": [0, 1, 2], "a": [-1, delta, 1], "b": [0, 0, 0]}
    result = audit_pair(data, selected(data, [0, 2]), epsilon=1)
    assert not result["relation_preserved"]
    moved = result["moved_events"][0]
    assert moved["original"]["start"] == moved["simplified"]["start"] == 1.0
    assert moved["start_shift_exact"] != "0"
    assert result["witness"]["x_exact"] != "1"


def test_modified_values_are_invalid_even_when_error_and_relation_hold():
    data = {"x": [0, 1], "a": [0, 0], "b": [3, 3]}
    simple = {"x": [0, 1], "a": [1, 1], "b": [3, 3]}
    result = audit_pair(data, simple, epsilon=2)
    assert result["error_within_bound"] and result["relation_preserved"]
    assert not result["source_vertices_preserved"]
    assert result["witness"]["kind"] == "source_vertex"


@pytest.mark.parametrize("data", [
    {"x": [0, 1], "a": [0, 0], "b": [0, 0]},
    {"x": [0, 1], "a": [0, 1], "b": [0, 0]},
    {"x": [0, 1], "a": [-1, 0], "b": [0, 0]},
    {"x": [1e-300, 2e-300, 3e-300], "a": [1e300, -1e300, 1e300], "b": [0, 0, 0]},
])
def test_degenerate_but_finite_identity(data):
    result = audit_pair(data, data, epsilon=0)
    assert result["status"] == "valid"
    json.dumps(result, allow_nan=False)


def test_error_bigger_than_binary64_remains_json_safe():
    data = {"x": [0, 1, 2], "a": [1e308, -1e308, 1e308], "b": [1e308, 1e308, 1e308]}
    result = audit_pair(data, selected(data, [0, 2]), epsilon=0)
    assert result["max_error"]["a"] is None
    assert F(result["max_error_exact"]["a"]) > F.from_float(1e308)
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("bad", [
    {"x": [0, 0], "a": [0, 1], "b": [1, 2]},
    {"x": [1, 0], "a": [0, 1], "b": [1, 2]},
    {"x": [0, 1], "a": [0, float("nan")], "b": [1, 2]},
    {"x": [0, 1], "a": [0, float("inf")], "b": [1, 2]},
    {"x": [0, 1], "a": [0], "b": [1, 2]},
    {"x": [0, 1], "a": [True, 1], "b": [1, 2]},
])
def test_invalid_inputs_raise_clear_value_error(bad):
    with pytest.raises(ValueError):
        audit_pair(bad, bad, epsilon=0)


@pytest.mark.parametrize("epsilon", [-1, float("nan"), float("inf"), True])
def test_invalid_epsilon(epsilon):
    data = {"x": [0, 1], "a": [0, 1], "b": [1, 2]}
    with pytest.raises(ValueError, match="epsilon"):
        audit_pair(data, data, epsilon=epsilon)


def test_domain_mismatch_and_invalid_policy():
    data = {"x": [0, 1], "a": [0, 1], "b": [1, 2]}
    with pytest.raises(ValueError, match="endpoints"):
        audit_pair(data, {"x": [0, 2], "a": [0, 1], "b": [1, 2]}, epsilon=1)
    with pytest.raises(ValueError, match="numeric_policy"):
        audit_pair(data, data, epsilon=1, numeric_policy="tolerant")


def test_independent_reference_random_crosscheck():
    rng = random.Random(418204)
    for case in range(120):
        n = rng.randrange(2, 10)
        xs = [F(0)]
        for _ in range(n - 1):
            xs.append(xs[-1] + F(rng.randrange(1, 6), rng.randrange(1, 5)))
        data = {"x": xs, "a": [F(rng.randrange(-4, 5), 3) for _ in xs],
                "b": [F(rng.randrange(-4, 5), 3) for _ in xs]}
        ia = [0] + [i for i in range(1, n - 1) if rng.random() < 0.6] + [n - 1]
        ib = ia if case % 2 else [0] + [i for i in range(1, n - 1) if rng.random() < 0.6] + [n - 1]
        simple = selected(data, ia, ib)
        epsilon = F(rng.randrange(0, 9), 3)
        production = audit_pair(data, simple, epsilon=epsilon)
        reference = audit_pair_reference(data, simple, epsilon=epsilon)
        for name in ("status", "relation_preserved", "error_within_bound", "source_vertices_preserved", "max_error_exact"):
            assert production[name] == reference[name], (case, name, data, simple)
