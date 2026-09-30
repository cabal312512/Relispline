"""Restricted event-window optimization, separate from strict semantics.

The output auditor is deliberately not imported here. See
docs/phase2_event_window.md for the retained-vertex event ownership proof.
"""
from __future__ import annotations

from fractions import Fraction
import heapq
import math
import numbers
import time

import numpy as np

from .core import EdgeOracle, validate_input
from .sweep import _Index, solve_sweep


def _number(value, name, *, nonnegative=False):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, numbers.Real):
        raise ValueError(f"{name} must be a finite real number")
    try:
        result = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"{name} exceeds finite binary64 range") from exc
    if not math.isfinite(result) or (nonnegative and result < 0):
        raise ValueError(f"{name} must be finite" + (" and nonnegative" if nonnegative else ""))
    if isinstance(value, numbers.Integral) and int(value) != int(result):
        raise ValueError(f"{name} integer must be exactly representable as binary64")
    if isinstance(value, Fraction) and value != Fraction(result):
        raise ValueError(f"{name} rational must be exactly representable as binary64")
    if isinstance(value, np.floating) and value != type(value)(result):
        raise ValueError(f"{name} must be exactly representable as binary64")
    return result


def delta_from_pixels(xmin, xmax, width, pixels):
    """q*(xmax-xmin)/W for a linear viewport, rounded DOWN to binary64.

    This is only a time-displacement budget, not a rendering/vision guarantee.
    Tiny positive conversions can conservatively round down to zero.
    """
    xmin,xmax = _number(xmin,"xmin"),_number(xmax,"xmax")
    width,pixels = _number(width,"width"),_number(pixels,"pixels",nonnegative=True)
    if xmax <= xmin or width <= 0:
        raise ValueError("xmax must exceed xmin and viewport width must be positive")
    exact = Fraction(pixels)*(Fraction(xmax)-Fraction(xmin))/Fraction(width)
    try:
        result = float(exact)
    except OverflowError as exc:
        raise ValueError("converted delta exceeds finite binary64 range") from exc
    if not math.isfinite(result):
        raise ValueError("converted delta exceeds finite binary64 range")
    return math.nextafter(result,-math.inf) if Fraction(result) > exact else result


class WindowRelation:
    """Optimizer-only event indexing; does not consume auditor event output."""
    policy = "event_window_isolated_disjoint"

    def __init__(self, x, a, b, epsilon, delta):
        self.index = _Index(x,a,b,epsilon)
        self.delta = Fraction(delta)
        z = self.index
        s,n = z.s,z.n
        roots = [z.roots[k] for k in range(n-1) if z.roots[k] is not None]
        zeros = np.flatnonzero(s == 0)
        contacts = False
        for k in zeros:
            before = k > 0 and s[k-1] == 0
            after = k+1 < n and s[k+1] == 0
            if before or after:
                continue
            if k > 0 and k+1 < n and s[k-1] == -s[k+1]:
                roots.append(z.qx[k])
            else:
                contacts = True
        self.roots = sorted(roots)
        reasons = []
        if not self.delta:
            reasons.append("delta_zero")
        if not s[0] or not s[-1]:
            reasons.append("endpoint_zero")
        if contacts:
            reasons.append("contact")
        if np.any((s[:-1] == 0) & (s[1:] == 0)):
            reasons.append("overlap")
        if any(r-self.delta <= z.qx[0] or r+self.delta >= z.qx[-1] for r in self.roots):
            reasons.append("window_touches_domain")
        if any(r+self.delta >= t-self.delta for r,t in zip(self.roots,self.roots[1:])):
            reasons.append("windows_not_disjoint")
        self.fallback_reasons = reasons
        self.effective_mode = "strict" if reasons else "event_window"

    def permits(self, i, j):
        z = self.index
        if self.fallback_reasons:
            return z.exact_relation(i,j)
        si,sj = int(z.s[i]),int(z.s[j])
        count = lambda sign:int(z.prefix[sign][j+1]-z.prefix[sign][i])
        if si == sj:
            return bool(si) and count(si) == j-i+1
        if not si or not sj:
            return count(sj if not si else si) == j-i
        zeros = count(0)
        direct = int(z.cross_prefix[j]-z.cross_prefix[i])
        if zeros == 0 and direct == 1:
            root = z.roots[int(z.next_cross[i])]
        elif zeros == 1 and direct == 0:
            root = z.qx[int(z.next_zero[i])]
        else:
            return False
        # |new_root-root| = |this residual| / |d[j]-d[i]|.
        residual = z.qd[i]*(z.qx[j]-root) + z.qd[j]*(root-z.qx[i])
        return abs(residual) <= self.delta*abs(z.qd[j]-z.qd[i])

    def permits_many(self, i, endpoints):
        z = self.index
        if self.fallback_reasons:
            return np.asarray([z.exact_relation(i,int(j)) for j in endpoints],dtype=bool)
        si = int(z.s[i])
        counts = {s:z.prefix[s][endpoints+1]-z.prefix[s][i] for s in (-1,0,1)}
        size = endpoints-i+1
        answer = np.zeros(len(endpoints),dtype=bool)
        for sj in (-1,0,1):
            same_end = z.s[endpoints] == sj
            if si == sj and si:
                answer |= same_end & (counts[si] == size)
            elif si != sj and (not si or not sj):
                answer |= same_end & (counts[sj if not si else si] == size-1)
        if si:
            direct = z.cross_prefix[endpoints]-z.cross_prefix[i]
            candidates = (z.s[endpoints] == -si) & (((counts[0] == 0) & (direct == 1)) | ((counts[0] == 1) & (direct == 0)))
            for position in np.flatnonzero(candidates):
                answer[position] = self.permits(i,int(endpoints[position]))
        return answer


def _local(x,a,b,epsilon,relation,deadline):
    """Priority-based legal deletion, with full original-span shape checking."""
    n = len(x)
    oracle = EdgeOracle(x,a,b,epsilon)
    left,right = np.arange(-1,n-1),np.arange(1,n+1)
    live = np.ones(n,dtype=bool)
    generation = np.zeros(n,dtype=np.int64)
    heap = []
    checks,removed = 0,0

    def push(k):
        if k <= 0 or k >= n-1 or not live[k]:
            return
        i,j = left[k],right[k]
        generation[k] += 1
        with np.errstate(all="ignore"):
            t = (x[k]-x[i])/(x[j]-x[i])
            score = max(abs(a[i]*(1-t)+a[j]*t-a[k]),abs(b[i]*(1-t)+b[j]*t-b[k]))
        heapq.heappush(heap,(float(score) if np.isfinite(score) else math.inf,k,int(generation[k])))

    status,reason = "complete","local_deletion_complete"
    for k in range(1,n-1):
        push(k)
    while heap:
        if deadline is not None and time.perf_counter() >= deadline:
            status,reason = "unknown","time_limit"
            break
        _,k,g = heapq.heappop(heap)
        if not live[k] or generation[k] != g:
            continue
        i,j = int(left[k]),int(right[k])
        checks += 1
        if not relation.permits(i,j) or not oracle.error_ok(i,j):
            continue
        live[k] = False
        left[j],right[i] = i,j
        removed += 1
        push(i)
        push(j)
    indices = np.flatnonzero(live).tolist()
    lower = max(2,len(relation.roots)+1)
    optimal = len(indices) == lower
    if optimal:
        status,reason = "complete","event_count_lower_bound_met"
    return {"indices":indices,"status":status,"reason":reason,"optimal":optimal,
            "lower_bound":lower,"upper_bound":len(indices),"bound_units":"common_knots",
            "stats":{"deletion_checks":checks,"removed_knots":removed},
            "numeric_policy":"old_scan_shape_filter_and_exact_window_relation"}


def solve_event_window(x,a,b,epsilon,delta,*,method="exact_sweep",backend="filtered",time_limit=None):
    """Algorithm-only solution; use public simplify_pair for independent audit.

    delta=0 and unsupported event configurations explicitly solve strict.
    Complete exact_sweep is globally minimal under the effective contract;
    completed local deletion by itself is not an optimality certificate.
    """
    started = time.perf_counter()
    if method not in ("exact_sweep","local"):
        raise ValueError("event_window supports method='exact_sweep' or 'local'")
    if backend not in ("filtered","fraction"):
        raise ValueError("backend must be 'filtered' or 'fraction'")
    if method == "local" and backend != "filtered":
        raise ValueError("event_window local uses the established scan filter; backend applies to exact_sweep")
    if time_limit is not None:
        time_limit = _number(time_limit,"time_limit",nonnegative=True)
    deadline = None if time_limit is None else started+time_limit
    x,a,b,epsilon = validate_input(x,a,b,epsilon)
    delta = _number(delta,"delta",nonnegative=True)
    relation = WindowRelation(x,a,b,epsilon,delta)
    if method == "local":
        result = _local(x,a,b,epsilon,relation,deadline)
    else:
        remaining = None if deadline is None else max(0.0,deadline-time.perf_counter())
        result = solve_sweep(x,a,b,epsilon,backend=backend,time_limit=remaining,
                             _relation=None if relation.fallback_reasons else relation)
        if not result["optimal"]:
            result["lower_bound"] = max(result["lower_bound"],len(relation.roots)+1)
    result.update({"requested_mode":"event_window","effective_mode":relation.effective_mode,
                   "fallback_to_strict":bool(relation.fallback_reasons),"fallback_reasons":relation.fallback_reasons,
                   "delta":delta,"effective_delta":0.0 if relation.fallback_reasons else delta,
                   "crossing_count":len(relation.roots),"method":method,"time_limit_seconds":time_limit})
    result["stats"]["including_scope_seconds"] = time.perf_counter()-started
    return result
