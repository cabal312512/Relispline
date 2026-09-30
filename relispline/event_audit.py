"""Independent output audit for the explicit, restricted event-window contract.

This module does not import an optimizer. Its exact event extraction and ordered
matching are separate from both the old strict auditor and new shortcut kernels.
The old auditor is reused only for shape, source provenance and strict fallback.
"""

from __future__ import annotations

from bisect import bisect_right
from fractions import Fraction

from .audit import _display, _prepare, _q, audit_pair


def _sign(value):
    return int(value > 0) - int(value < 0)


def _value(curve, t):
    i = min(len(curve.x) - 2, max(0, bisect_right(curve.x, t) - 1))
    left, right = curve.x[i], curve.x[i + 1]
    return ((right - t) * curve.y[i] + (t - left) * curve.y[i + 1]) / (right - left)


def _difference(a, b, t):
    return _value(a, t) - _value(b, t)


def _events(a, b):
    """Classify maximal zero-vertex runs, then strict sign-flipping cells.

    This path neither consumes the old auditor's zero profile nor uses an
    optimizer's event-prefix or next-event arrays.
    """
    grid = sorted(set(a.x) | set(b.x))
    values = [_difference(a, b, t) for t in grid]
    result = []
    i = 0
    while i < len(grid):
        if values[i] != 0:
            i += 1
            continue
        end = i
        while end + 1 < len(grid) and values[end + 1] == 0:
            end += 1
        left = _sign(values[i - 1]) if i else None
        right = _sign(values[end + 1]) if end + 1 < len(grid) else None
        if i != end:
            kind = "overlap"
        elif left == -1 and right == 1:
            kind = "crossing_up"
        elif left == 1 and right == -1:
            kind = "crossing_down"
        else:
            kind = "contact"
        result.append({"kind": kind, "start": grid[i], "end": grid[end],
                       "left_sign": left, "right_sign": right})
        i = end + 1
    for i, (u, v) in enumerate(zip(values, values[1:])):
        if (u < 0 < v) or (v < 0 < u):
            # Barycentric root formula, independent of optimizer root equations.
            root = (abs(v) * grid[i] + abs(u) * grid[i + 1]) / (abs(u) + abs(v))
            result.append({"kind": "crossing_up" if u < v else "crossing_down",
                           "start": root, "end": root,
                           "left_sign": _sign(u), "right_sign": _sign(v)})
    return sorted(result, key=lambda event: event["start"])


def _event_json(event):
    return {"kind": event["kind"], "type": event["kind"],
            "start": _display(event["start"]), "start_exact": str(event["start"]),
            "end": _display(event["end"]), "end_exact": str(event["end"]),
            "left_sign": event["left_sign"], "right_sign": event["right_sign"]}


def _delta(value):
    result = _q(value, "delta")
    if result < 0:
        raise ValueError("delta must be finite and nonnegative")
    return result


def _classification(a, b, delta):
    events = _events(a, b)
    reasons = []
    if delta == 0:
        reasons.append("delta_zero")
    if a.y[0] == b.y[0] or a.y[-1] == b.y[-1]:
        reasons.append("endpoint_zero")
    if any(event["kind"] == "contact" for event in events):
        reasons.append("contact")
    if any(event["kind"] == "overlap" for event in events):
        reasons.append("overlap")
    crossings = [event for event in events if event["kind"].startswith("crossing_")]
    windows = [(event["start"] - delta, event["start"] + delta) for event in crossings]
    if any(left <= a.x[0] or right >= a.x[-1] for left, right in windows):
        reasons.append("window_touches_domain")
    if any(right >= following_left for (_, right), (following_left, _) in zip(windows, windows[1:])):
        reasons.append("windows_not_disjoint")
    return events, crossings, windows, reasons


def _classification_json(a, b, delta, events, crossings, windows, reasons):
    return {
        "requested_mode": "event_window", "effective_mode": "strict" if reasons else "event_window",
        "supported": not reasons, "event_window_supported": not reasons,
        "fallback_to_strict": bool(reasons), "fallback_reasons": reasons,
        "delta": _display(delta), "delta_exact": str(delta),
        "effective_delta": 0.0 if reasons else _display(delta),
        "effective_delta_exact": "0" if reasons else str(delta),
        "events": [_event_json(event) for event in events], "crossing_count": len(crossings),
        "initial_sign": _sign(a.y[0] - b.y[0]),
        "windows": [{"event_index": i, "original_x": _display(event["start"]),
                     "original_x_exact": str(event["start"]), "kind": event["kind"],
                     "start": _display(left), "start_exact": str(left),
                     "end": _display(right), "end_exact": str(right)}
                    for i, (event, (left, right)) in enumerate(zip(crossings, windows))],
    }


def classify_event_input(original, *, delta):
    """Explain supported scope or explicit strict-fallback reasons, JSON safely."""
    oa, ob, _, _, _ = _prepare(original, original, 0)
    delta = _delta(delta)
    events, crossings, windows, reasons = _classification(oa, ob, delta)
    return _classification_json(oa, ob, delta, events, crossings, windows, reasons)


def _outside_check(oa, ob, sa, sb, original_events, simple_events, intervals):
    cuts = set(oa.x + ob.x + sa.x + sb.x)
    for event in original_events + simple_events:
        cuts.update((event["start"], event["end"]))
    merged = []
    for left, right in sorted(intervals):
        if merged and left <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], right))
        else:
            merged.append((left, right))
    starts = [left for left, _ in merged]
    cuts = sorted(cuts)
    for i, left in enumerate(cuts):
        probes = (left, (left + cuts[i + 1]) / 2) if i + 1 < len(cuts) else (left,)
        for t in probes:
            k = bisect_right(starts, t) - 1
            if k >= 0 and t <= merged[k][1]:
                continue
            original = _difference(oa, ob, t)
            simple = _difference(sa, sb, t)
            if _sign(original) != _sign(simple):
                return False, {"kind": "outside_moved_intervals", "x": _display(t), "x_exact": str(t),
                               "original_sign": _sign(original), "simplified_sign": _sign(simple)}
    return True, None


def _source_witness(oa, ob, sa, sb):
    if sa.x != sb.x:
        return {"kind": "common_indices", "message": "event_window requires one shared original-index grid"}
    for name, old, new in (("a", oa, sa), ("b", ob, sb)):
        source = dict(zip(old.x, old.y))
        for x, y in zip(new.x, new.y):
            if source.get(x) != y:
                return {"kind": "source_vertex", "curve": name, "x": _display(x), "x_exact": str(x)}
    return None


def _match_json(i, old, new, left, right, delta):
    shift = new["start"] - old["start"]
    return {"event_index": i, "kind": old["kind"], "simplified_kind": new["kind"],
            "original_x": _display(old["start"]), "original_x_exact": str(old["start"]),
            "simplified_x": _display(new["start"]), "simplified_x_exact": str(new["start"]),
            "displacement": _display(shift), "displacement_exact": str(shift),
            "absolute_displacement": _display(abs(shift)), "absolute_displacement_exact": str(abs(shift)),
            "window_start": _display(left), "window_start_exact": str(left),
            "window_end": _display(right), "window_end_exact": str(right),
            "window_semantics": "effective_contract", "within_delta": abs(shift) <= delta}


def audit_event_window(original, simplified, *, epsilon, delta, numeric_policy="robust"):
    """Audit ordered event displacement and full-domain shape independently.

    Unsupported original configurations and delta=0 are audited under strict
    semantics and explicitly labelled. A supported shifted result can be valid
    here while ``strict_relation_preserved`` is false. Common original indices
    are mandatory even though the old strict diagnostic accepts separate grids.
    """
    strict = audit_pair(original, simplified, epsilon=epsilon, numeric_policy=numeric_policy)
    oa, ob, sa, sb, epsilon = _prepare(original, simplified, epsilon)
    delta = _delta(delta)
    original_events, old_crossings, windows, reasons = _classification(oa, ob, delta)
    scope = _classification_json(oa, ob, delta, original_events, old_crossings, windows, reasons)
    source_witness = _source_witness(oa, ob, sa, sb)
    report = dict(strict)
    report.update({key: value for key, value in scope.items() if key not in ("events", "initial_sign")})
    report.update({"mode": "event_window", "strict_relation_preserved": strict["relation_preserved"],
                   "initial_sign_original": _sign(oa.y[0] - ob.y[0]),
                   "initial_sign_simplified": _sign(sa.y[0] - sb.y[0]),
                   "event_matching_policy": "ordered one-to-one exact crossing directions and bounded root displacement"})
    if reasons:
        valid = strict["valid"] and source_witness is None
        matches = []
        if valid:
            new_crossings = [event for event in _events(sa, sb) if event["kind"].startswith("crossing_")]
            matches = [_match_json(i, old, new, old["start"], old["start"], Fraction(0))
                       for i, (old, new) in enumerate(zip(old_crossings, new_crossings))]
        report.update({"valid": valid, "status": "valid" if valid else "invalid",
                       "relation_contract_valid": strict["relation_preserved"],
                       "witness": source_witness or strict["witness"],
                       "event_matches": matches, "max_crossing_displacement": 0.0 if valid else None,
                       "max_crossing_displacement_exact": "0" if valid else None,
                       "outside_moved_intervals_valid": strict["relation_preserved"]})
        return report

    simple_events = _events(sa, sb)
    new_crossings = [event for event in simple_events if event["kind"].startswith("crossing_")]
    only_crossings = len(new_crossings) == len(simple_events)
    same_count = len(old_crossings) == len(new_crossings)
    same_directions = same_count and all(old["kind"] == new["kind"] for old, new in zip(old_crossings, new_crossings))
    initial_equal = report["initial_sign_original"] == report["initial_sign_simplified"]
    matches, intervals = [], []
    for i, (old, new, (left, right)) in enumerate(zip(old_crossings, new_crossings, windows)):
        intervals.append((min(old["start"], new["start"]), max(old["start"], new["start"])))
        matches.append(_match_json(i, old, new, left, right, delta))
    shifts_ok = same_count and all(match["within_delta"] for match in matches)
    outside_ok, outside_witness = _outside_check(oa, ob, sa, sb, original_events, simple_events, intervals)
    relation_ok = only_crossings and same_count and same_directions and initial_equal and shifts_ok and outside_ok
    witness = source_witness
    if witness is None and not only_crossings:
        event = next(event for event in simple_events if not event["kind"].startswith("crossing_"))
        witness = {"kind": "unsupported_output_event", "event": _event_json(event)}
    if witness is None and not same_count:
        witness = {"kind": "event_count", "original_count": len(old_crossings), "simplified_count": len(new_crossings)}
    if witness is None and not same_directions:
        witness = {"kind": "event_direction", "event_index": next(i for i, match in enumerate(matches) if match["kind"] != match["simplified_kind"])}
    if witness is None and not initial_equal:
        witness = {"kind": "initial_sign", "original_sign": report["initial_sign_original"], "simplified_sign": report["initial_sign_simplified"]}
    if witness is None and not shifts_ok:
        match = next(match for match in matches if not match["within_delta"])
        witness = {**match, "kind": "event_displacement", "event_kind": match["kind"], "delta_exact": str(delta)}
    if witness is None and not outside_ok:
        witness = outside_witness
    if witness is None and not strict["error_within_bound"]:
        name = next(name for name in ("a", "b") if Fraction(strict["max_error_exact"][name]) > epsilon)
        witness = {"kind": "error", "curve": name, "x": strict["error_locations"][name],
                   "x_exact": strict["error_locations_exact"][name], "error": strict["max_error"][name],
                   "error_exact": strict["max_error_exact"][name], "epsilon_exact": str(epsilon)}
    maximum = max((Fraction(match["absolute_displacement_exact"]) for match in matches), default=Fraction(0))
    valid = relation_ok and strict["error_within_bound"] and source_witness is None
    report.update({"valid": valid, "status": "valid" if valid else "invalid", "relation_valid": relation_ok,
                   "relation_contract_valid": relation_ok, "event_count_equal": same_count,
                   "event_directions_preserved": same_directions, "displacement_within_delta": shifts_ok,
                   "outside_moved_intervals_valid": outside_ok, "event_matches": matches,
                   "max_crossing_displacement": _display(maximum) if same_count else None,
                   "max_crossing_displacement_exact": str(maximum) if same_count else None,
                   "events": {"original": [_event_json(event) for event in original_events],
                              "simplified": [_event_json(event) for event in simple_events]},
                   "witness": witness})
    return report
