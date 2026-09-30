"""Relispline: shared-index two-polyline simplification with independent audit."""
from __future__ import annotations
import time
import numbers
from .audit import audit_pair, audit_pair_reference
from .core import compute_indices, validate_input

__version__ = "0.5.0"
__all__ = ["simplify_pair", "audit_pair", "audit_pair_reference", "audit_event_window", "audit_ordered_event_window", "window_sweep", "delta_from_pixels", "__version__"]
__all__ += ["simplify_many", "audit_many"]
__all__ += ["simplify_bytes", "audit_bytes"]
__all__ += ["compress_bytes"]


def compress_bytes(x,series,**kwargs):
    """Return a finite-budget selected file and its independent audit report."""
    from .byte_product import compress_bytes as compress
    return compress(x,series,**kwargs)


def simplify_bytes(x,series,**kwargs):
    """Explicit shared-time byte objective; never changes simplify_many defaults."""
    from .bytes import simplify_bytes as simplify
    return simplify(x,series,**kwargs)


def audit_bytes(original,simplified,**kwargs):
    from .byte_audit import audit_bytes as audit
    return audit(original,simplified,**kwargs)

def simplify_many(x,series,**kwargs):
    """Simplify 2--8 curves on independent original grids with strict relations."""
    from .many import simplify_many as simplify
    return simplify(x,series,**kwargs)

def audit_many(original,simplified,*,epsilon,relations='all'):
    """Audit explicitly supplied errors and relations; never trust result rules."""
    from .many_audit import audit_many as audit
    return audit(original,simplified,epsilon=epsilon,relations=relations)


def simplify_pair(x, a, b, *, epsilon, method="auto", max_knots=None,
                  mode="strict", delta=0, backend="filtered", time_limit=None):
    """Return untouched common-index data, metadata and a whole-domain audit.

    `max_knots` is a reporting constraint, never permission to relax error or
    topology. A proved lower bound may certify budget infeasibility. Strict
    auto retains the anchor baseline; event_window auto selects exact_sweep.
    time_limit is a cooperative solver limit, excluding the mandatory audit.
    A timed-out solver can return a valid result without an optimality claim.
    """
    started = time.perf_counter()
    x, a, b, epsilon = validate_input(x,a,b,epsilon,max_knots)
    if mode not in ("strict", "event_window", "event_window_ordered"):
        raise ValueError("mode must be 'strict', 'event_window' or 'event_window_ordered'")
    if backend not in ("filtered", "fraction"):
        raise ValueError("backend must be 'filtered' or 'fraction'")
    actual_method = ("anchor" if mode == "strict" else "exact_sweep") if method == "auto" else method
    algorithm_start = time.perf_counter()
    if mode == "event_window_ordered":
        from .ordered_event_window import solve_ordered_event_window
        solver = solve_ordered_event_window(x,a,b,epsilon,delta,method=actual_method,
                                           backend=backend,time_limit=time_limit)
    elif mode == "event_window":
        from .event_window import solve_event_window
        solver = solve_event_window(x,a,b,epsilon,delta,method=actual_method,
                                   backend=backend,time_limit=time_limit)
    else:
        if isinstance(delta, bool) or not isinstance(delta,numbers.Real) or delta != 0:
            raise ValueError("strict mode requires delta=0; choose mode='event_window' for time tolerance")
        if actual_method == "exact_sweep":
            from .sweep import solve_sweep
            solver = solve_sweep(x,a,b,epsilon,backend=backend,time_limit=time_limit)
        else:
            if time_limit is not None or backend != "filtered":
                raise ValueError("backend and time_limit options require exact_sweep in strict mode")
            indices = compute_indices(x,a,b,epsilon,actual_method)
            optimal = actual_method == "exact"
            solver = {"indices":indices,"status":"complete","optimal":optimal,
                      "reason":"legacy_exact" if optimal else "heuristic_complete",
                      "lower_bound":len(indices) if optimal else 2,"upper_bound":len(indices)}
    algorithm_seconds = time.perf_counter()-algorithm_start
    indices = solver["indices"]
    simplified = {"x": x[indices].tolist(), "a": a[indices].tolist(), "b": b[indices].tolist()}
    audit_start = time.perf_counter()
    original = {"x":x,"a":a,"b":b}
    report = (audit_ordered_event_window(original,simplified,epsilon=epsilon,delta=delta)
              if mode == "event_window_ordered" else audit_event_window(original,simplified,epsilon=epsilon,delta=delta)
              if mode == "event_window" else audit_pair(original,simplified,epsilon=epsilon))
    audit_seconds = time.perf_counter()-audit_start
    if mode in ("event_window", "event_window_ordered") and (solver["effective_mode"] != report["effective_mode"] or
                                    solver["fallback_reasons"] != report["fallback_reasons"]):
        raise RuntimeError("optimizer and independent auditor disagree on event-window scope")
    if report["status"] != "valid" or not report["common_indices_contract"]:
        raise RuntimeError(f"internal result failed independent audit: {report['witness']}")
    budget_met = max_knots is None or len(indices) <= max_knots
    return {
        "schema_version": 3 if mode == "event_window_ordered" else 2, "package_version": __version__, "mode": mode,
        "requested_mode": mode, "validity": report["status"],
        "optimality": "optimal" if solver["optimal"] else "unknown",
        "fallback_to_strict": solver.get("fallback_to_strict", False),
        "effective_mode": solver.get("effective_mode", "strict"),
        "delta": float(delta), "fallback_reasons": solver.get("fallback_reasons", []),
        "method": actual_method, "requested_method": method,
        "status": solver["status"], "reason": solver.get("reason"),
        "optimal": solver["optimal"], "indices": indices,
        "lower_bound": solver["lower_bound"], "upper_bound": solver["upper_bound"],
        "bound_units": "common_knots", "solver": solver,
        "simplified": simplified, "input_knots": len(x),
        "knot_count": len(indices), "vertex_count": 2*len(indices),
        "epsilon": epsilon, "max_knots": None if max_knots is None else int(max_knots),
        "budget_met": bool(budget_met),
        "budget_status": "met" if budget_met else ("infeasible" if solver["lower_bound"] > max_knots
                           else "unknown" if solver["status"] == "unknown" else "not_met_by_method"),
        "compression_ratio": len(x)/len(indices), "audit": report,
        "timing_seconds": {"algorithm":algorithm_seconds,"audit":audit_seconds,
                           "end_to_end":time.perf_counter()-started},
    }


def audit_event_window(original, simplified, *, epsilon, delta, numeric_policy="robust"):
    """Independently check the explicitly requested event-window contract."""
    from .event_audit import audit_event_window as audit
    return audit(original,simplified,epsilon=epsilon,delta=delta,numeric_policy=numeric_policy)


def delta_from_pixels(xmin, xmax, width, pixels):
    """Convert linear viewport pixels to a conservative data-time budget."""
    from .event_window import delta_from_pixels as convert
    return convert(xmin,xmax,width,pixels)


def audit_ordered_event_window(original, simplified, *, epsilon, delta, numeric_policy="robust"):
    """Independently check exact ordered crossing displacement, including overlap."""
    from .ordered_event_audit import audit_ordered_event_window as audit
    return audit(original,simplified,epsilon=epsilon,delta=delta,numeric_policy=numeric_policy)


def window_sweep(x,a,b,*,epsilon,deltas,method="exact_sweep",backend="filtered",time_limit=None):
    """Evaluate <=32 explicitly listed deltas; no continuous Pareto-front claim.

    Previous valid output can improve a timed/heuristic incumbent after a fresh
    audit, but never transfers optimality. All computations and checks are timed.
    """
    from .event_window import _number
    values=list(deltas)
    if not 1 <= len(values) <= 32:raise ValueError("Provide 1 to 32 explicit delta values")
    values=[_number(v,"delta",nonnegative=True) for v in values]
    if any(u>=v for u,v in zip(values,values[1:])):raise ValueError("delta values must be strictly increasing")
    x,a,b,epsilon=validate_input(x,a,b,epsilon)
    original={"x":x,"a":a,"b":b};rows=[];previous=None
    for delta in values:
        started=time.perf_counter()
        result=simplify_pair(x,a,b,epsilon=epsilon,mode="event_window_ordered",delta=delta,
                             method=method,backend=backend,time_limit=time_limit)
        if previous is not None and previous["knot_count"]<result["knot_count"]:
            reaudit_started=time.perf_counter()
            checked=audit_ordered_event_window(original,previous["simplified"],epsilon=epsilon,delta=delta)
            result["timing_seconds"]["incumbent_reaudit"]=time.perf_counter()-reaudit_started
            if not checked["valid"]:raise RuntimeError("Increasing delta violated incumbent feasibility")
            if result["optimal"]:raise RuntimeError("Completed exact optimum contradicts a smaller valid incumbent")
            ids=previous["indices"][:]
            result.update(indices=ids,simplified={k:v[ids].tolist() for k,v in original.items()},audit=checked,
                          knot_count=len(ids),vertex_count=2*len(ids),upper_bound=len(ids),compression_ratio=len(x)/len(ids),
                          incumbent_from_delta=previous["delta"])
            result["solver"]={**result["solver"],"indices":ids,"upper_bound":len(ids),"incumbent_from_delta":previous["delta"]}
        result["timing_seconds"]["solver_call_end_to_end"]=result["timing_seconds"]["end_to_end"]
        result["timing_seconds"]["sweep_step_end_to_end"]=time.perf_counter()-started
        result["timing_seconds"]["end_to_end"]=result["timing_seconds"]["sweep_step_end_to_end"]
        rows.append(result);previous=result
    return {"schema_version":3,"package_version":__version__,"mode":"event_window_ordered",
            "epsilon":epsilon,"deltas":values,"rows":rows,"curve_semantics":"discrete evaluated points only; unknown results are not optima"}
