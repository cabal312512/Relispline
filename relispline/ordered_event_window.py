"""Ordered event-window solvers; overlapping windows require no extra DP state.

The zero-vertex-inclusive variation-count proof is in DESIGN_PHASE3.md. Reuse
the frozen 0.2 edge predicates, not its restricted eligibility rule. The new
auditor is independent and is invoked only by the public output wrapper.
"""
from __future__ import annotations
from fractions import Fraction
import heapq
import math
import time
import numpy as np
from .core import EdgeOracle, validate_input
from .event_window import WindowRelation, _number
from .sweep import _Index, solve_sweep

MODE='event_window_ordered'


class OrderedRelation(WindowRelation):
    policy='ordered_crossings_fixed_original_indices'

    def __init__(self,x,a,b,epsilon,delta):
        self.index=_Index(x,a,b,epsilon)
        self.delta=Fraction(delta)
        z=self.index;s=z.s;n=z.n
        self.roots=[root for root in z.roots if root is not None]
        contacts=False
        for k in np.flatnonzero(s==0):
            if (k and s[k-1]==0) or (k+1<n and s[k+1]==0):continue
            if 0<k<n-1 and s[k-1]==-s[k+1]:self.roots.append(z.qx[k])
            else:contacts=True
        self.roots.sort()
        reasons=[]
        if not s[0] or not s[-1]:reasons.append('endpoint_zero')
        if contacts:reasons.append('contact')
        if np.any((s[:-1]==0)&(s[1:]==0)):reasons.append('overlap')
        self.event_type_supported=not reasons
        self.fallback_reasons=(['delta_zero'] if not self.delta else [])+reasons
        self.effective_mode='strict' if self.fallback_reasons else MODE


def _delete(x,a,b,epsilon,relation,start,deadline):
    """Legal deletion of one already feasible seed; no error accumulation."""
    n=len(x);oracle=EdgeOracle(x,a,b,epsilon)
    left=np.full(n,-1,dtype=np.int64);right=np.full(n,n,dtype=np.int64)
    live=np.zeros(n,dtype=bool);live[start]=True;generation=np.zeros(n,dtype=np.int64)
    for i,j in zip(start,start[1:]):right[i]=j;left[j]=i
    queue=[];checks=0;removed=0
    def push(k):
        if k<=0 or k>=n-1 or not live[k]:return
        i,j=left[k],right[k];generation[k]+=1
        with np.errstate(all='ignore'):
            t=(x[k]-x[i])/(x[j]-x[i])
            score=max(abs(a[i]*(1-t)+a[j]*t-a[k]),abs(b[i]*(1-t)+b[j]*t-b[k]))
        heapq.heappush(queue,(float(score) if np.isfinite(score) else math.inf,k,int(generation[k])))
    for k in start[1:-1]:push(k)
    complete=True
    while queue:
        if deadline is not None and time.perf_counter()>=deadline:complete=False;break
        _,k,g=heapq.heappop(queue)
        if not live[k] or g!=generation[k]:continue
        i,j=int(left[k]),int(right[k]);checks+=1
        if relation.permits(i,j) and oracle.error_ok(i,j):
            live[k]=False;right[i]=j;left[j]=i;removed+=1;push(i);push(j)
    return np.flatnonzero(live).tolist(),{'complete':complete,'checks':checks,'removed':removed,'seed_knots':len(start)}


def solve_ordered_event_window(x,a,b,epsilon,delta,*,method='exact_sweep',backend='filtered',time_limit=None):
    started=time.perf_counter()
    if method not in ('exact_sweep','local'):raise ValueError('ordered mode supports exact_sweep or local')
    if backend not in ('filtered','fraction') or (method=='local' and backend!='filtered'):
        raise ValueError('backend must be filtered/fraction; local uses the original filtered scan')
    if time_limit is not None:time_limit=_number(time_limit,'time_limit',nonnegative=True)
    deadline=None if time_limit is None else started+time_limit
    x,a,b,epsilon=validate_input(x,a,b,epsilon);delta=_number(delta,'delta',nonnegative=True)
    relation=OrderedRelation(x,a,b,epsilon,delta)
    lower=max(2,len(relation.roots)+1)
    if method=='exact_sweep':
        remaining=None if deadline is None else max(0.0,deadline-time.perf_counter())
        result=solve_sweep(x,a,b,epsilon,backend=backend,time_limit=remaining,
                           _relation=None if relation.fallback_reasons else relation)
        if not result['optimal']:result['lower_bound']=max(result['lower_bound'],lower)
    else:
        full=list(range(len(x)))
        first,first_stats=_delete(x,a,b,epsilon,relation,full,deadline)
        candidates=[first];stages=[dict(start='all_original_points',**first_stats)]
        # A second deterministic seed is part of the algorithm, never free
        # post-hoc selection. Its construction, audit and deletion are timed.
        if deadline is None or time.perf_counter()<deadline:
            seed_start=time.perf_counter()
            seed_limit=None if deadline is None else max(0.0,deadline-time.perf_counter())
            seed_result=solve_sweep(x,a,b,epsilon,time_limit=seed_limit)
            seed=seed_result['indices']
            from .audit import audit_pair
            original={'x':x,'a':a,'b':b}
            simple={k:original[k][seed] for k in original}
            checked=audit_pair(original,simple,epsilon=epsilon)
            if not checked['valid'] or not checked['common_indices_contract']:raise RuntimeError('Strict seed failed independent audit')
            seed_cost=time.perf_counter()-seed_start
            second,second_stats=_delete(x,a,b,epsilon,relation,seed,deadline)
            candidates.append(second);stages.append(dict(start='audited_strict_exact',seed_construction_audit_seconds=seed_cost,
                                                         seed_search_status=seed_result['status'],seed_optimal=seed_result['optimal'],**second_stats))
        best=min(candidates,key=lambda ids:(len(ids),ids))
        completed=len(stages)==2 and all(s['complete'] for s in stages)
        result={'indices':best,'status':'complete' if completed else 'unknown','reason':'two_start_local_deletion_complete' if completed else 'time_limit',
                'optimal':False,'lower_bound':lower,'upper_bound':len(best),'bound_units':'common_knots',
                'numeric_policy':'frozen_original_span_shape_filter_and_exact_relation','stats':{'starts':stages,'all_start_costs_included':True}}
    result.update(requested_mode=MODE,effective_mode=relation.effective_mode,event_type_supported=relation.event_type_supported,
                  fallback_to_strict=bool(relation.fallback_reasons),fallback_reasons=relation.fallback_reasons,
                  delta=delta,effective_delta=0.0 if relation.fallback_reasons else delta,
                  crossing_count=len(relation.roots),method=method,time_limit_seconds=time_limit)
    result['stats']['including_scope_seconds']=time.perf_counter()-started
    return result
