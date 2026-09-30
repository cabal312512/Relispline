"""Exact strict simplification with streamed quadratic slope envelopes.

The reference backend uses Fraction arithmetic throughout. The filtered backend
encloses slope envelopes with outward-rounded binary64 operations; uncertainty
causes one exact sweep of that row, never an interior scan for each edge. Neither
backend imports an audit kernel or stores the shortcut graph.
"""
from __future__ import annotations

from fractions import Fraction
import math
import time

import numpy as np


class _Deadline(Exception):
    pass


def _check_deadline(deadline):
    if deadline is not None and time.perf_counter() >= deadline:
        raise _Deadline


def _stats(n, backend):
    return {
        "backend": backend, "input_points": n, "candidate_edges": n*(n-1)//2,
        "rows_completed": 0, "shape_filter_accepts": 0, "shape_filter_rejects": 0,
        "shape_filter_ambiguous": 0, "shape_fraction_rows": 0,
        "shape_fraction_steps": 0, "shape_empty_envelope_stops": 0,
        "relation_candidates": 0, "relation_root_candidates": 0,
        "relation_root_filter_rejects": 0, "relation_root_exact_checks": 0,
        "relation_external_checks": 0,
        "feasible_edges_evaluated": 0, "dp_relaxations": 0,
        "timing_seconds": {key:0.0 for key in (
            "validation", "preprocess", "shape_filter", "shape_exact",
            "relation", "dynamic_programming", "total")},
        "space_policy": "O(n) numeric/index items; no stored edge graph; Fraction bit sizes additional",
    }


class _Index:
    """Independent sign prefixes and next-event indices for strict shortcuts."""
    def __init__(self, x, a, b, epsilon):
        self.x,self.a,self.b = x,a,b
        self.n = len(x)
        self.qx = [Fraction(float(v)) for v in x]
        self.qa = [Fraction(float(v)) for v in a]
        self.qb = [Fraction(float(v)) for v in b]
        self.qe = Fraction(float(epsilon))
        self.qd = [u-v for u,v in zip(self.qa,self.qb)]
        self.s = (a > b).astype(np.int8) - (a < b).astype(np.int8)
        self.prefix = {sign:np.r_[0,np.cumsum(self.s == sign)] for sign in (-1,0,1)}
        direct = self.s[:-1]*self.s[1:] == -1
        self.cross_prefix = np.r_[0,np.cumsum(direct)]
        self.next_zero = np.full(self.n,self.n,dtype=np.int64)
        self.next_cross = np.full(self.n,self.n,dtype=np.int64)
        self.roots = [None]*self.n
        zero,cross = self.n,self.n
        for k in range(self.n-1,-1,-1):
            if self.s[k] == 0:
                zero = k
            if k < self.n-1 and direct[k]:
                cross = k
                d0,d1 = self.qd[k],self.qd[k+1]
                self.roots[k] = (d1*self.qx[k]-d0*self.qx[k+1])/(d1-d0)
            self.next_zero[k],self.next_cross[k] = zero,cross

    def exact_relation(self, i, j):
        si,sj = int(self.s[i]),int(self.s[j])
        size = j-i+1
        counts = lambda sign:int(self.prefix[sign][j+1]-self.prefix[sign][i])
        if si == sj:
            return counts(si) == size
        if not si or not sj:
            return counts(sj if not si else si) == size-1
        zeros = counts(0)
        crossings = int(self.cross_prefix[j]-self.cross_prefix[i])
        if zeros == 0 and crossings == 1:
            root = self.roots[int(self.next_cross[i])]
        elif zeros == 1 and crossings == 0:
            root = self.qx[int(self.next_zero[i])]
        else:
            return False
        return self.qd[i]*(self.qx[j]-root) + self.qd[j]*(root-self.qx[i]) == 0


def _fraction_shape_row(index, i, stats, deadline=None):
    """Test the candidate before adding its constraints to the next envelope."""
    started = time.perf_counter()
    stats["shape_fraction_rows"] += 1
    answer = np.zeros(index.n-i-1,dtype=bool)
    lower,upper = [None,None],[None,None]
    try:
        for position,j in enumerate(range(i+1,index.n)):
            if position % 32 == 0:
                _check_deadline(deadline)
            stats["shape_fraction_steps"] += 1
            dx = index.qx[j]-index.qx[i]
            radius = index.qe/dx if index.qe else index.qe
            accepted = True
            for curve,y in enumerate((index.qa,index.qb)):
                slope = (y[j]-y[i])/dx
                if lower[curve] is not None and not lower[curve] <= slope <= upper[curve]:
                    accepted = False
                lo,hi = slope-radius,slope+radius
                if lower[curve] is None or lo > lower[curve]:
                    lower[curve] = lo
                if upper[curve] is None or hi < upper[curve]:
                    upper[curve] = hi
            answer[position] = accepted
            # Intersections only shrink as constraints are added. This stops
            # only after an EMPTY envelope, never after a failed endpoint.
            if any(lo > hi for lo,hi in zip(lower,upper)):
                stats["shape_empty_envelope_stops"] += 1
                break
        return answer
    finally:
        stats["timing_seconds"]["shape_exact"] += time.perf_counter()-started


def _down(values):
    return np.nextafter(values,-np.inf)


def _up(values):
    return np.nextafter(values,np.inf)


def _divide_positive(nlo, nhi, dlo, dhi):
    """Interval division by a positive interval, including negative numerators."""
    lo = _down(nlo/np.where(nlo >= 0,dhi,dlo))
    hi = _up(nhi/np.where(nhi >= 0,dlo,dhi))
    return lo,hi


def _filtered_shape_row(index, i, stats, deadline=None):
    started = time.perf_counter()
    count = index.n-i-1
    accepted = np.ones(count,dtype=bool)
    rejected = np.zeros(count,dtype=bool)
    usable = True
    with np.errstate(all="ignore"):
        dx = index.x[i+1:]-index.x[i]
        dlo,dhi = _down(dx),_up(dx)
        if np.any(dlo <= 0) or not np.all(np.isfinite(dhi)):
            usable = False
        if usable:
            for y in (index.a,index.b):
                if np.all(y[i+1:] == y[i]):
                    continue  # Exact zero error for a constant curve.
                delta = y[i+1:]-y[i]
                ylo,yhi = _down(delta),_up(delta)
                slope_lo,slope_hi = _divide_positive(ylo,yhi,dlo,dhi)
                lower_lo,lower_hi = _divide_positive(_down(ylo-float(index.qe)),_up(yhi-float(index.qe)),dlo,dhi)
                upper_lo,upper_hi = _divide_positive(_down(ylo+float(index.qe)),_up(yhi+float(index.qe)),dlo,dhi)
                if not all(np.all(np.isfinite(v)) for v in (slope_lo,slope_hi,lower_lo,lower_hi,upper_lo,upper_hi)):
                    usable = False
                    break
                # Each shifted envelope contains exactly i < k < j.
                llo = np.r_[-np.inf,np.maximum.accumulate(lower_lo)[:-1]]
                lhi = np.r_[-np.inf,np.maximum.accumulate(lower_hi)[:-1]]
                ulo = np.r_[np.inf,np.minimum.accumulate(upper_lo)[:-1]]
                uhi = np.r_[np.inf,np.minimum.accumulate(upper_hi)[:-1]]
                accepted &= (slope_lo >= lhi) & (slope_hi <= ulo)
                rejected |= (slope_hi < llo) | (slope_lo > uhi)
    if not usable:
        accepted[:] = False
        rejected[:] = False
    accepted[0],rejected[0] = True,False  # Original adjacent edges.
    uncertain = ~(accepted | rejected)
    stats["shape_filter_accepts"] += int(np.count_nonzero(accepted))
    stats["shape_filter_rejects"] += int(np.count_nonzero(rejected))
    stats["shape_filter_ambiguous"] += int(np.count_nonzero(uncertain))
    stats["timing_seconds"]["shape_filter"] += time.perf_counter()-started
    _check_deadline(deadline)
    if np.any(uncertain):
        reference = _fraction_shape_row(index,i,stats,deadline)
        accepted[uncertain] = reference[uncertain]
    return accepted


def _product_bounds(alo, ahi, blo, bhi):
    products = (alo*blo,alo*bhi,ahi*blo,ahi*bhi)
    return _down(np.minimum.reduce(products)),_up(np.maximum.reduce(products))


def _root_may_match(index, i, endpoints, root):
    """One-sided zero-equation rejection; equality always needs exact fallback."""
    with np.errstate(all="ignore"):
        rounded = float(root)
        rlo,rhi = _down(rounded),_up(rounded)
        di = index.a[i]-index.b[i]
        dj = index.a[endpoints]-index.b[endpoints]
        p0lo,p0hi = _product_bounds(_down(di),_up(di),_down(index.x[endpoints]-rhi),_up(index.x[endpoints]-rlo))
        p1lo,p1hi = _product_bounds(_down(dj),_up(dj),_down(rlo-index.x[i]),_up(rhi-index.x[i]))
        lo,hi = _down(p0lo+p1lo),_up(p0hi+p1hi)
        finite = np.isfinite(lo) & np.isfinite(hi)
        return ~finite | ((lo <= 0) & (hi >= 0))


def _relation_row(index, i, mask, stats, backend, deadline=None):
    started = time.perf_counter()
    try:
        endpoints = np.arange(i+1,index.n,dtype=np.int64)
        answer = np.zeros(len(endpoints),dtype=bool)
        candidates = np.asarray(mask,dtype=bool)
        stats["relation_candidates"] += int(np.count_nonzero(candidates))
        si = int(index.s[i])
        size = endpoints-i+1
        counts = {s:index.prefix[s][endpoints+1]-index.prefix[s][i] for s in (-1,0,1)}
        for sj in (-1,0,1):
            selected = candidates & (index.s[endpoints] == sj)
            if si == sj:
                answer |= selected & (counts[si] == size)
            elif not si or not sj:
                answer |= selected & (counts[sj if not si else si] == size-1)
        opposite = candidates & (index.s[endpoints] == -si) if si else np.zeros(len(endpoints),dtype=bool)
        # Adjacent edges are original segments and require no root calculation.
        answer[0] = bool(candidates[0])
        opposite[0] = False
        crossings = index.cross_prefix[endpoints]-index.cross_prefix[i]
        for kind in ("cross","zero"):
            if kind == "cross":
                possible = opposite & (counts[0] == 0) & (crossings == 1)
                k = int(index.next_cross[i])
                root = index.roots[k] if k < index.n else None
            else:
                possible = opposite & (counts[0] == 1) & (crossings == 0)
                k = int(index.next_zero[i])
                root = index.qx[k] if k < index.n else None
            positions = np.flatnonzero(possible)
            if not len(positions):
                continue
            stats["relation_root_candidates"] += len(positions)
            if backend == "filtered":
                remaining = _root_may_match(index,i,endpoints[positions],root)
                stats["relation_root_filter_rejects"] += int(np.count_nonzero(~remaining))
                positions = positions[remaining]
            for iteration,position in enumerate(positions):
                if iteration % 32 == 0:
                    _check_deadline(deadline)
                j = int(endpoints[position])
                stats["relation_root_exact_checks"] += 1
                answer[position] = index.qd[i]*(index.qx[j]-root) + index.qd[j]*(root-index.qx[i]) == 0
        _check_deadline(deadline)
        stats["feasible_edges_evaluated"] += int(np.count_nonzero(answer))
        return answer
    finally:
        stats["timing_seconds"]["relation"] += time.perf_counter()-started


def _prepare(x,a,b,epsilon,backend):
    if backend not in ("fraction","filtered"):
        raise ValueError("sweep backend must be 'fraction' or 'filtered'")
    # Sharing only the input contract, never an optimizer/auditor predicate.
    from .core import validate_input
    return validate_input(x,a,b,epsilon)


def _custom_relation_row(relation, i, mask, stats, deadline=None):
    """Private policy hook: the policy must make exact, independent edge decisions."""
    started = time.perf_counter()
    answer = np.zeros(len(mask),dtype=bool)
    positions = np.flatnonzero(mask)
    endpoints = positions+i+1
    stats["relation_candidates"] += len(positions)
    try:
        _check_deadline(deadline)
        if len(positions) and callable(getattr(relation,"permits_many",None)):
            decisions = np.asarray(relation.permits_many(i,endpoints))
            if decisions.shape != positions.shape or decisions.dtype.kind != "b":
                raise ValueError("private relation permits_many must return a matching Boolean vector")
            answer[positions] = decisions
            stats["relation_external_checks"] += len(positions)
            _check_deadline(deadline)
        else:
            for iteration,(position,j) in enumerate(zip(positions,endpoints)):
                if iteration % 32 == 0:
                    _check_deadline(deadline)
                decision = relation.permits(i,int(j))
                if not isinstance(decision,(bool,np.bool_)):
                    raise ValueError("private relation permits must return a Boolean")
                answer[position] = decision
                stats["relation_external_checks"] += 1
        stats["feasible_edges_evaluated"] += int(np.count_nonzero(answer))
        return answer
    finally:
        stats["timing_seconds"]["relation"] += time.perf_counter()-started


def all_edge_decisions(x,a,b,epsilon,*,backend="filtered",_relation=None):
    """Yield every (i,j,feasible), in increasing start/end order, without caching.

    This diagnostic generator deliberately does not perform DP cost pruning.
    The caller can create O(n²) storage by collecting its output; the generator
    itself retains O(n) items.
    """
    x,a,b,epsilon = _prepare(x,a,b,epsilon,backend)
    index,stats = _Index(x,a,b,epsilon),_stats(len(x),backend)
    shape_row = _fraction_shape_row if backend == "fraction" else _filtered_shape_row
    for i in range(len(x)-1):
        shape = shape_row(index,i,stats)
        feasible = (_relation_row(index,i,shape,stats,backend) if _relation is None
                    else _custom_relation_row(_relation,i,shape,stats))
        for position,value in enumerate(feasible):
            yield i,i+position+1,bool(value)


def solve_sweep(x,a,b,epsilon,*,backend="filtered",time_limit=None,_relation=None):
    """Solve the full strict shortcut DAG with O(n) stored numeric/index items.

    ``time_limit`` is a cooperative wall-time limit in seconds, including input
    validation, preparation and solver work; it does not include external audit.
    Timeout returns a feasible path and rigorous [2, len(path)] knot bounds,
    never claims that the partially explored DAG proves optimality. Experiments
    additionally impose a process deadline because individual array operations
    and input validation cannot be interrupted by this cooperative mechanism.

    ``_relation`` is a private integration hook, never a relaxed strict default.
    Its ``permits(i,j)`` or vectorized ``permits_many(i,endpoints)`` must return
    exact Boolean edge decisions and permit every original adjacent edge. Its
    global constraint must compose over edges for this DAG proof to apply.
    """
    started = time.perf_counter()
    if time_limit is not None:
        try:
            valid_limit = (not isinstance(time_limit,bool) and isinstance(time_limit,(int,float))
                           and math.isfinite(time_limit) and time_limit >= 0)
        except OverflowError:
            valid_limit = False
        if not valid_limit:
            raise ValueError("time_limit must be finite, nonnegative seconds or None")
    deadline = started+time_limit if time_limit is not None else None
    x,a,b,epsilon = _prepare(x,a,b,epsilon,backend)
    n = len(x)
    stats = _stats(n,backend)
    stats["timing_seconds"]["validation"] = time.perf_counter()-started
    # Known feasible adjacent-edge paths give an upper bound even at time zero.
    distance = np.arange(1,n+1,dtype=np.int64)
    parent = np.arange(-1,n-1,dtype=np.int64)
    status,reason = "complete","full_topological_sweep"
    try:
        if n == 2:
            reason = "lower_bound_met"
        else:
            _check_deadline(deadline)
            preprocess = time.perf_counter()
            index = _Index(x,a,b,epsilon)
            stats["timing_seconds"]["preprocess"] = time.perf_counter()-preprocess
            shape_row = _fraction_shape_row if backend == "fraction" else _filtered_shape_row
            for i in range(n-1):
                _check_deadline(deadline)
                shape = shape_row(index,i,stats,deadline)
                improving = distance[i]+1 < distance[i+1:]
                feasible = (_relation_row(index,i,shape & improving,stats,backend,deadline)
                            if _relation is None else
                            _custom_relation_row(_relation,i,shape & improving,stats,deadline))
                begin_dp = time.perf_counter()
                positions = np.flatnonzero(feasible)+i+1
                distance[positions] = distance[i]+1
                parent[positions] = i
                stats["dp_relaxations"] += len(positions)
                stats["timing_seconds"]["dynamic_programming"] += time.perf_counter()-begin_dp
                stats["rows_completed"] += 1
                if distance[-1] == 2:
                    reason = "lower_bound_met"
                    break
    except _Deadline:
        status,reason = "unknown","time_limit"
    path,k = [],n-1
    while k >= 0:
        path.append(int(k))
        k = int(parent[k])
    path.reverse()
    optimum = status == "complete"
    stats["timing_seconds"]["total"] = time.perf_counter()-started
    return {"indices":path,"status":status,"reason":reason,"optimal":optimum,
            "lower_bound":len(path) if optimum else 2,"upper_bound":len(path),
            "bound_units":"common_knots","time_limit_seconds":time_limit,
            "relation_policy":"strict" if _relation is None else getattr(_relation,"policy","custom_private"),
            "numeric_policy":"exact_binary64_with_fraction_envelopes" if backend == "fraction" else "outward_slope_envelopes_with_exact_row_fallback",
            "stats":stats}


exact_sweep = solve_sweep
