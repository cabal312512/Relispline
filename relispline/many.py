"""Public independently gridded 2--8 curve API with mandatory whole-output audit."""
import numbers
import time
import numpy as np
from .many_input import validate_many,output_curves
from .many_audit import audit_many
from .many_search import solve_many

def simplify_many(x,series,*,epsilon,relations='all',names=None,representation='independent_original',
                  method='witness_search',backend='filtered',time_limit=None,max_nodes=2000,max_vertices=None,
                  graph_memory_bytes=256*1024**2,state_memory_bytes=64*1024**2,margin=None,decompose=None,incumbent=None,local_seed=True):
    start=time.perf_counter()
    x,ys,eps,pairs,names=validate_many(x,series,epsilon,relations,names)
    if max_vertices is not None and (isinstance(max_vertices,(bool,np.bool_)) or not isinstance(max_vertices,numbers.Integral) or max_vertices<0):
        raise ValueError('max_vertices must be a nonnegative integer')
    solver=solve_many(x,ys,eps,relations=pairs,names=names,representation=representation,method=method,backend=backend,
                      time_limit=time_limit,max_nodes=max_nodes,graph_memory_bytes=graph_memory_bytes,state_memory_bytes=state_memory_bytes,
                      margin=margin,decompose=decompose,incumbent=incumbent,local_seed=local_seed)
    curves=output_curves(x,ys,solver['indices'],names);then=time.perf_counter()
    audit=audit_many({'x':x,'series':ys,'names':names},curves,epsilon=eps,relations=pairs)
    audit_time=time.perf_counter()-then
    if not audit['valid']:raise RuntimeError(f'Internal independent-grid output failed whole-domain audit: {audit["witness"]}')
    if representation=='common_original' and not audit['common_indices_contract']:raise RuntimeError('Common output used different grids')
    from . import __version__
    total=audit['total_vertices'];met=max_vertices is None or total<=max_vertices
    return {'schema_version':4,'package_version':__version__,'requested_mode':solver['requested_mode'],'effective_mode':solver['effective_mode'],
            'representation':representation,'fallback_to_old_mode':False,'names':list(names),'curves':curves,
            'input_samples_per_curve':len(x),'input_total_vertices':len(x)*len(ys),'total_vertices':total,
            'per_curve_vertices':audit['per_curve_vertices'],'union_timestamps':audit['union_timestamps'],
            'epsilon':list(eps),'protected_relations':[list(v) for v in pairs],'protects_all_pairs':audit['protects_all_pairs'],
            'validity':audit['validity'],'optimal':solver['optimal'],'optimality':solver['optimality'],'status':solver['status'],'reason':solver['reason'],
            'lower_bound':solver['lower_bound'],'upper_bound':solver['upper_bound'],'absolute_gap':solver['absolute_gap'],'relative_gap':solver['relative_gap'],
            'bound_units':'total_vertices','max_vertices':int(max_vertices) if max_vertices is not None else None,'budget_met':met,
            'budget_status':'met' if met else 'infeasible' if solver['lower_bound']>max_vertices else 'unknown',
            'method':method,'solver':solver,'audit':audit,
            'timing_seconds':{'algorithm':solver['algorithm_seconds'],'audit':audit_time,'end_to_end':time.perf_counter()-start}}
