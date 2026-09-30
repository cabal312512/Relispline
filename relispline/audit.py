"""Independent, whole-domain audit of two piecewise-linear curves.

All predicates and reported guarantees use exact rational arithmetic. A Python
float is interpreted as its exact stored binary value, not its printed decimal.
This module deliberately imports neither the optimizer nor its edge kernel.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
import math
from numbers import Integral, Rational, Real
from typing import Any


def _q(value: Any, name: str) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(f"{name} must contain finite numbers, not booleans")
    if isinstance(value, Integral):
        answer = Fraction(int(value))
    elif isinstance(value, Rational):
        answer = Fraction(value)
    elif isinstance(value, Real):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"{name} must contain only finite numbers")
        # Preserve a NumPy floating scalar's stored precision too. Python
        # float.as_integer_ratio is exactly Fraction.from_float semantics.
        ratio = getattr(value, "as_integer_ratio", None)
        answer = Fraction(*ratio()) if ratio is not None else Fraction.from_float(number)
    else:
        raise ValueError(f"{name} must contain real numbers")
    # Coordinates must be representable by the library's binary64 data API.
    try:
        finite = math.isfinite(float(answer))
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"{name} must contain finite binary64-range numbers")
    return answer


def _sign(value: Fraction) -> int:
    return (value > 0) - (value < 0)


def _display(value: Fraction) -> float | None:
    """Never emit an infinity, even if a finite-input difference overflows."""
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


@dataclass(frozen=True)
class _Curve:
    x: tuple[Fraction, ...]
    y: tuple[Fraction, ...]

    def at(self, t: Fraction) -> Fraction:
        i = max(0, min(len(self.x) - 2, bisect_right(self.x, t) - 1))
        if t == self.x[i]:
            return self.y[i]
        if t == self.x[i + 1]:
            return self.y[i + 1]
        return self.y[i] + (self.y[i + 1] - self.y[i]) * (
            (t - self.x[i]) / (self.x[i + 1] - self.x[i])
        )

    def on(self, grid: list[Fraction]) -> list[Fraction]:
        """Linear sweep, including exact vertex shortcuts."""
        result = []
        i = 0
        for t in grid:
            while i + 1 < len(self.x) - 1 and self.x[i + 1] < t:
                i += 1
            if t == self.x[i]:
                result.append(self.y[i])
            elif t == self.x[i + 1]:
                result.append(self.y[i + 1])
            else:
                result.append(self.y[i] + (self.y[i + 1] - self.y[i]) * (
                    (t - self.x[i]) / (self.x[i + 1] - self.x[i])
                ))
        return result


def _curve(x: Any, y: Any, name: str) -> _Curve:
    try:
        xs = tuple(_q(v, f"{name}.x") for v in x)
        ys = tuple(_q(v, f"{name}.y") for v in y)
    except TypeError as exc:
        raise ValueError(f"{name}: x and y must be one-dimensional sequences") from exc
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError(f"{name}: x and y must have equal lengths >= 2")
    if any(u >= v for u, v in zip(xs, xs[1:])):
        raise ValueError(f"{name}.x must be strictly increasing")
    return _Curve(xs, ys)


def _prepare(original: Mapping, simplified: Mapping, epsilon: Any):
    if not isinstance(original, Mapping) or not isinstance(simplified, Mapping):
        raise ValueError("original and simplified must be mappings")
    eps = _q(epsilon, "epsilon")
    if eps < 0:
        raise ValueError("epsilon must be nonnegative")
    try:
        original_a = _curve(original["x"], original["a"], "original.a")
        original_b = _curve(original["x"], original["b"], "original.b")
        if "simplified" in simplified:
            simplified = simplified["simplified"]
        if "x" in simplified:
            simple_a = _curve(simplified["x"], simplified["a"], "simplified.a")
            simple_b = _curve(simplified["x"], simplified["b"], "simplified.b")
        else:
            simple_a = _curve(simplified["a"]["x"], simplified["a"]["y"], "simplified.a")
            simple_b = _curve(simplified["b"]["x"], simplified["b"]["y"], "simplified.b")
    except (KeyError, TypeError) as exc:
        raise ValueError("expected x/a/b or separate a/b mappings with x/y") from exc
    domain = (original_a.x[0], original_a.x[-1])
    for curve in (simple_a, simple_b):
        if (curve.x[0], curve.x[-1]) != domain:
            raise ValueError("each simplified curve must retain both domain endpoints")
    return original_a, original_b, simple_a, simple_b, eps


@dataclass(frozen=True)
class _Profile:
    zeros: tuple[tuple[Fraction, Fraction], ...]
    signs: tuple[tuple[Fraction, Fraction, int], ...]
    events: tuple[dict, ...]


def _event(start, end, left, right):
    if start != end:
        kind = "overlap"
    elif left == -1 and right == 1:
        kind = "crossing_up"
    elif left == 1 and right == -1:
        kind = "crossing_down"
    else:
        kind = "contact"
    return {"kind": kind, "start": start, "end": end,
            "left_sign": left, "right_sign": right}


def _profile(a: _Curve, b: _Curve) -> _Profile:
    grid = sorted(set(a.x) | set(b.x))
    delta = [u - v for u, v in zip(a.on(grid), b.on(grid))]
    raw = []
    for i, (u, v) in enumerate(zip(grid, grid[1:])):
        p, q = delta[i], delta[i + 1]
        if p == 0 and q == 0:
            raw.append((u, v))
        elif p == 0:
            raw.append((u, u))
        elif q == 0:
            raw.append((v, v))
        elif (p > 0) != (q > 0):
            root = u + (v - u) * p / (p - q)
            raw.append((root, root))
    zeros = []
    for start, end in raw:
        if zeros and start <= zeros[-1][1]:
            zeros[-1] = (zeros[-1][0], max(end, zeros[-1][1]))
        else:
            zeros.append((start, end))
    signs = []
    cursor = grid[0]
    for start, end in zeros:
        if cursor < start:
            t = (cursor + start) / 2
            signs.append((cursor, start, _sign(a.at(t) - b.at(t))))
        cursor = end
    if cursor < grid[-1]:
        t = (cursor + grid[-1]) / 2
        signs.append((cursor, grid[-1], _sign(a.at(t) - b.at(t))))
    # Outside-domain sign is None, distinct from equality.
    left_signs = {v: sign for _, v, sign in signs}
    right_signs = {u: sign for u, _, sign in signs}
    events = tuple(_event(u, v, left_signs.get(u), right_signs.get(v)) for u, v in zeros)
    return _Profile(tuple(zeros), tuple(signs), events)


def _event_json(event: dict) -> dict:
    return {"kind": event["kind"], "type": event["kind"], "start": _display(event["start"]),
            "end": _display(event["end"]), "start_exact": str(event["start"]),
            "end_exact": str(event["end"]), "left_sign": event["left_sign"],
            "right_sign": event["right_sign"]}


def _event_key(event):
    return tuple(event[k] for k in ("kind", "start", "end", "left_sign", "right_sign"))


def _compare_events(original, simplified):
    old = {_event_key(event): event for event in original}
    new = {_event_key(event): event for event in simplified}
    absent = [e for key, e in old.items() if key not in new]
    extra = [e for key, e in new.items() if key not in old]
    old_groups, new_groups = defaultdict(list), defaultdict(list)
    for event in absent:
        old_groups[(event["kind"], event["left_sign"], event["right_sign"])].append(event)
    for event in extra:
        new_groups[(event["kind"], event["left_sign"], event["right_sign"])].append(event)
    moved, lost, fabricated = [], [], []
    for key in sorted(old_groups.keys() | new_groups.keys(), key=str):
        previous, current = old_groups[key], new_groups[key]
        paired = min(len(previous), len(current))
        for before, after in zip(previous[:paired], current[:paired]):
            shift_start = after["start"] - before["start"]
            shift_end = after["end"] - before["end"]
            moved.append({"original": _event_json(before), "simplified": _event_json(after),
                          "start_shift": _display(shift_start), "end_shift": _display(shift_end),
                          "start_shift_exact": str(shift_start), "end_shift_exact": str(shift_end)})
        lost.extend(_event_json(e) for e in previous[paired:])
        fabricated.extend(_event_json(e) for e in current[paired:])
    return fabricated, lost, moved


def _max_error(original: _Curve, simplified: _Curve):
    grid = sorted(set(original.x) | set(simplified.x))
    errors = [abs(u - v) for u, v in zip(original.on(grid), simplified.on(grid))]
    i = max(range(len(grid)), key=errors.__getitem__)
    return errors[i], grid[i]


def _source_preserved(original: _Curve, simplified: _Curve):
    source = dict(zip(original.x, original.y))
    for x, y in zip(simplified.x, simplified.y):
        if x not in source or source[x] != y:
            return False, x
    return True, None


def _relation_witness(oa, ob, sa, sb, original_profile, simple_profile):
    # With roots added, every function has constant nonzero sign on each open
    # cell. Endpoints and one rational midpoint therefore give a certificate
    # of *failure* even when its interval has no representable float inside.
    cuts = {oa.x[0], oa.x[-1]}
    for profile in (original_profile, simple_profile):
        for start, end in profile.zeros:
            cuts.update((start, end))
    cuts = sorted(cuts)
    probes = []
    for i, point in enumerate(cuts):
        probes.append(point)
        if i + 1 < len(cuts):
            probes.append((point + cuts[i + 1]) / 2)
    for t in probes:
        original_delta, simplified_delta = oa.at(t) - ob.at(t), sa.at(t) - sb.at(t)
        if _sign(original_delta) != _sign(simplified_delta):
            return {"kind": "relation", "x": _display(t), "x_exact": str(t),
                    "original_sign": _sign(original_delta), "simplified_sign": _sign(simplified_delta),
                    "original_difference_exact": str(original_delta),
                    "simplified_difference_exact": str(simplified_delta)}
    raise AssertionError("profile disagreement must have a relation witness")


def audit_pair(original, simplified, *, epsilon, numeric_policy="robust") -> dict:
    """Audit all t, permitting distinct output x grids for diagnostic methods.

    ``valid`` means the error, exact sign and original-vertex requirements all
    hold. ``common_indices_contract`` separately states whether the shared-grid
    requirement holds; independent LTTB is still geometrically auditable.
    Invalid data raise ValueError. Finite accepted input uses exact predicates,
    so there is no numerical ambiguity and no routine ``unknown`` outcome.
    """
    if numeric_policy not in ("robust", "exact"):
        raise ValueError("numeric_policy must be 'robust' or 'exact'")
    oa, ob, sa, sb, eps = _prepare(original, simplified, epsilon)
    ep_a, ep_b = _max_error(oa, sa), _max_error(ob, sb)
    op, sp = _profile(oa, ob), _profile(sa, sb)
    relation = op.zeros == sp.zeros and op.signs == sp.signs
    error_ok = ep_a[0] <= eps and ep_b[0] <= eps
    preserved_a, bad_a = _source_preserved(oa, sa)
    preserved_b, bad_b = _source_preserved(ob, sb)
    source_ok = preserved_a and preserved_b
    valid = relation and error_ok and source_ok
    fabricated, lost, moved = _compare_events(op.events, sp.events)
    witness = None
    if not relation:
        witness = _relation_witness(oa, ob, sa, sb, op, sp)
    elif not error_ok:
        name, (error, t) = ("a", ep_a) if ep_a[0] > eps else ("b", ep_b)
        witness = {"kind": "error", "curve": name, "x": _display(t), "x_exact": str(t),
                   "error": _display(error), "error_exact": str(error), "epsilon_exact": str(eps)}
    elif not source_ok:
        name, t = ("a", bad_a) if not preserved_a else ("b", bad_b)
        witness = {"kind": "source_vertex", "curve": name, "x": _display(t), "x_exact": str(t)}
    return {
        "status": "valid" if valid else "invalid", "valid": valid,
        "numeric_policy": numeric_policy,
        "numeric_interpretation": "exact rational values of supplied numbers; floats use their stored binary value",
        "max_error": {"a": _display(ep_a[0]), "b": _display(ep_b[0])},
        "max_error_exact": {"a": str(ep_a[0]), "b": str(ep_b[0])},
        "error_locations": {"a": _display(ep_a[1]), "b": _display(ep_b[1])},
        "error_locations_exact": {"a": str(ep_a[1]), "b": str(ep_b[1])},
        "error_within_bound": error_ok, "relation_preserved": relation,
        "relation_valid": relation,
        "source_vertices_preserved": source_ok, "shared_x": sa.x == sb.x,
        "common_indices_contract": source_ok and sa.x == sb.x,
        "events": {"original": [_event_json(e) for e in op.events],
                   "simplified": [_event_json(e) for e in sp.events]},
        "fabricated_events": fabricated, "lost_events": lost, "moved_events": moved,
        "event_summary": {"original": len(op.events), "simplified": len(sp.events),
                          "fabricated": len(fabricated), "lost": len(lost), "moved": len(moved)},
        "event_matching_policy": "exact match, then ordered pairing by kind and neighboring signs; diagnostic only",
        "witness": witness,
    }


def audit_pair_reference(original, simplified, *, epsilon) -> dict:
    """Slow independent Fraction oracle: all breakpoints, all roots, midpoints.

    Input parsing is shared, but interpolation, roots and the relation decision
    are computed afresh. No production profile or optimizer predicate is used.
    Intended for small cross-checks, not benchmark-scale repeated auditing.
    """
    oa, ob, sa, sb, eps = _prepare(original, simplified, epsilon)

    def value(curve, t):
        for i in range(len(curve.x) - 1):
            left, right = curve.x[i], curve.x[i + 1]
            if left <= t <= right:
                # Barycentric expression rather than production's slope form.
                return ((right - t) * curve.y[i] + (t - left) * curve.y[i + 1]) / (right - left)
        raise AssertionError("reference probe is outside the domain")

    base = sorted(set(oa.x + ob.x + sa.x + sb.x))
    probes = set(base)
    for left, right in zip(base, base[1:]):
        for first, second in ((oa, ob), (sa, sb)):
            dl = value(first, left) - value(second, left)
            dr = value(first, right) - value(second, right)
            if dl * dr < 0:
                # Opposite-sign weighted average yields the unique zero.
                probes.add((abs(dr) * left + abs(dl) * right) / (abs(dl) + abs(dr)))
    cuts = sorted(probes)
    probes.update((left + right) / 2 for left, right in zip(cuts, cuts[1:]))
    relation = True
    witness = None
    for t in sorted(probes):
        p = value(oa, t) - value(ob, t)
        q = value(sa, t) - value(sb, t)
        # Deliberately do not use the production sign helper.
        same = (p == 0 and q == 0) or (p < 0 and q < 0) or (p > 0 and q > 0)
        if not same:
            relation = False
            witness = {"kind": "relation", "x_exact": str(t)}
            break
    errors, locations = {}, {}
    for name, old, new in (("a", oa, sa), ("b", ob, sb)):
        values = [(abs(value(old, t) - value(new, t)), t) for t in base]
        error, t = max(values, key=lambda pair: pair[0])
        errors[name], locations[name] = error, t
    source = all(any(x == ox and y == oy for ox, oy in zip(old.x, old.y))
                 for old, new in ((oa, sa), (ob, sb)) for x, y in zip(new.x, new.y))
    error_ok = all(error <= eps for error in errors.values())
    valid = relation and error_ok and source
    return {"status": "valid" if valid else "invalid", "valid": valid,
            "numeric_policy": "fraction_reference", "relation_preserved": relation,
            "source_vertices_preserved": source, "error_within_bound": error_ok,
            "max_error": {name: _display(error) for name, error in errors.items()},
            "max_error_exact": {name: str(error) for name, error in errors.items()},
            "error_locations": {name: _display(t) for name, t in locations.items()},
            "error_locations_exact": {name: str(t) for name, t in locations.items()},
            "witness": witness}
