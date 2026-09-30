"""Explicit byte objective; legacy vertex APIs and their defaults are unchanged."""
import math,numbers,time
from .many_input import validate_many,output_curves
from .byte_audit import audit_bytes
from .byte_codec import encode_bytes,header_bytes
from .byte_search import payload,fast_blocks,fast_local_blocks,WeightedPaths,byte_best_response,joint_search
from .many_graph import ShapeGraph,ResourceLimit
from .many_conflicts import Conflicts
from .many_search import _margins,solve_many
from .sweep import _Deadline,_check_deadline

class _BoundMet(Exception):
    """An independently audited incumbent attains a valid global lower bound."""

def simplify_bytes(x,series,*,epsilon,relations='all',names=None,mode='research',method='best_response',
                   time_limit=5,max_nodes=2000,block_size=32,starts='fast',prices=True,cost_branch=True,cache=True,
                   graph_memory_bytes=128*1024**2,state_memory_bytes=32*1024**2,vectorized=True,block_engine='hybrid'):
    """Minimize CG05 shared_events_fixed bytes under unchanged strict geometry.

    Time covers validation, seeds, complete graphs, search and independent audits.
    Interrupted auditing is explicit. Only fully audited improvements are accepted.
    Global certificates concern this one raw layout, never transport compression.
    """
    start=time.perf_counter()
    if isinstance(time_limit,bool) or not isinstance(time_limit,numbers.Real) or not math.isfinite(time_limit) or time_limit<0:raise ValueError('finite nonnegative time_limit required')
    for key,v in [('max_nodes',max_nodes),('block_size',block_size),('graph_memory_bytes',graph_memory_bytes),('state_memory_bytes',state_memory_bytes)]:
        if isinstance(v,bool) or not isinstance(v,numbers.Integral) or v<(2 if key=='block_size' else 0):raise ValueError('invalid '+key)
    if mode not in ('fast','research') or method not in ('best_response','joint'):raise ValueError('unknown byte mode/method')
    if starts not in ('fast','common','point','all','original'):raise ValueError('unknown byte starts')
    if block_engine not in ('local','chord','hybrid'):raise ValueError('unknown block engine')
    if not all(isinstance(v,bool) for v in (prices,cost_branch,cache,vectorized)):raise ValueError('ablation switches must be boolean')
    deadline=start+time_limit
    x,ys,eps,pairs,names=validate_many(x,series,epsilon,relations,names);n=len(x);p=len(ys)
    from . import __version__
    original={'x':x,'series':ys,'names':names}
    base={'schema_version':5,'package_version':__version__,'objective':'bytes','representation':'independent_original','layout':'shared_events_fixed','input_samples_per_curve':n,
          'names':list(names),'epsilon':list(eps),'protected_relations':[list(v) for v in pairs]}
    paths=tuple(tuple(range(n)) for _ in ys);base['curves']=output_curves(x,ys,paths,names);H=header_bytes(base)
    best=payload(paths);lower=16*p+26;best_audit=audit_bytes(original,base,epsilon=eps,relations=pairs,deadline=deadline)
    first_original=time.perf_counter()-start;first_compressed=None;audit_seconds=best_audit.get('seconds',0)
    stats={'graph_seconds':0.,'seed_seconds':0.,'search_seconds':0.,'br_seconds':0.,'graphs_complete':False,'accepted':0,'seeds':[]}
    reason='fast_complete';graphlist=[];weighted=None;seed_start=None
    def accept(new):
        nonlocal paths,best,best_audit,audit_seconds,first_compressed
        if payload(new)>=best:return False
        _check_deadline(deadline);out={**base,'curves':output_curves(x,ys,new,names)}
        then=time.perf_counter();a=audit_bytes(original,out,epsilon=eps,relations=pairs,deadline=deadline);audit_seconds+=time.perf_counter()-then
        if a['valid'] is None:raise _Deadline()
        if not a['valid']:raise RuntimeError('byte candidate failed independent audit: '+str(a))
        actual=len(encode_bytes(out))-H
        if actual!=payload(new):raise RuntimeError('predicted/encoded byte objective disagree')
        paths=tuple(tuple(v) for v in new);best=actual;best_audit=a;stats['accepted']+=1
        if first_compressed is None:first_compressed=time.perf_counter()-start
        if best==lower:raise _BoundMet()
        return True
    try:
        _check_deadline(deadline)
        if best==lower and best_audit['valid'] is True:raise _BoundMet()
        seed_start=time.perf_counter()
        if starts!='original':
            seed_deadline=min(deadline,start+time_limit*(.6 if mode=='fast' else .25))
            if block_engine=='hybrid':
                chord_deadline=time.perf_counter()+(seed_deadline-time.perf_counter())*.35
                seed,bs=fast_blocks(x,ys,eps,pairs,names,chord_deadline,block_size)
                # Within each fixed block, keep the cheaper existing seed.
                # Unfinished blocks retain that seed, not the original prefix.
                if payload(seed)>16*p+26:
                    seed,local_stats=fast_local_blocks(x,ys,eps,pairs,names,seed_deadline,block_size,min(graph_memory_bytes,16*1024**2),incumbent=seed)
                    bs.update(local_stats)
                bs['block_engine']='hybrid'
            elif block_engine=='local':seed,bs=fast_local_blocks(x,ys,eps,pairs,names,seed_deadline,block_size,min(graph_memory_bytes,16*1024**2))
            else:seed,bs=fast_blocks(x,ys,eps,pairs,names,seed_deadline,block_size)
            stats.update(bs);accept(seed)
            stats['seeds'].append({'kind':'fast','payload_bytes':payload(seed),'seconds':time.perf_counter()-seed_start})
        if mode=='research' and starts in ('common','point','all'):
            kinds=['common','point'] if starts=='all' else [starts]
            for kind in kinds:
                _check_deadline(deadline);then=time.perf_counter();remaining=deadline-then
                r=solve_many(x,ys,eps,names=names,relations=pairs,representation='common_original' if kind=='common' else 'independent_original',
                             method='common_exact' if kind=='common' else 'witness_search',time_limit=min(time_limit*.15,remaining*.25),max_nodes=max_nodes,
                             graph_memory_bytes=graph_memory_bytes,state_memory_bytes=state_memory_bytes)
                accept(r['indices']);stats['seeds'].append({'kind':kind,'payload_bytes':payload(r['indices']),'seconds':time.perf_counter()-then,'optimal_vertices':r['optimal']})
        stats['seed_seconds']=time.perf_counter()-seed_start
        if mode=='research':
            then=time.perf_counter()
            try:
                for y,e in zip(ys,eps):graphlist.append(ShapeGraph(x,y,e,'filtered',deadline,graph_memory_bytes//p))
            finally:stats['graph_seconds']=time.perf_counter()-then
            stats['graphs_complete']=True
            active,margins=_margins(graphlist,eps,pairs);stats['margin_certificates']=margins
            weighted=WeightedPaths(graphlist,deadline,cache=cache,vectorized=vectorized);conflicts=Conflicts(graphlist,active,deadline,8192 if cache else 0)
            minima=[weighted.shortest(c,[1]*n) for c in range(p)];ll=[v[0] for v in minima];lower=8*sum(ll)+13*max(ll)
            # Basic graph lower bound remains valid even if later work stops.
            if lower<best:
                then=time.perf_counter();br_deadline=deadline if method=='best_response' else then+(deadline-then)*.35
                weighted.deadline=br_deadline;conflicts.deadline=br_deadline
                try:
                    _,brstats=byte_best_response(paths,weighted,conflicts,accept,br_deadline);stats.update(brstats);reason='conditional_optimum' if brstats['br_converged'] else 'br_sweep_limit'
                except _Deadline:reason='time_limit'
                finally:stats['br_seconds']=time.perf_counter()-then
                weighted.deadline=deadline;conflicts.deadline=deadline
            if method=='joint' and lower<best:
                then=time.perf_counter()
                _,lb,js=joint_search(paths,weighted,conflicts,accept,deadline,max_nodes,prices,cost_branch,state_memory_bytes)
                lower=max(lower,lb);stats.update(js);stats['search_seconds']=time.perf_counter()-then;reason=js['reason']
            stats['conflict_tests']=conflicts.tests;stats['conflict_cache_hits']=conflicts.hits
    except _BoundMet:
        reason='bounds_equal'
        if seed_start is not None and not graphlist:stats['seed_seconds']=time.perf_counter()-seed_start
    except _Deadline:reason='time_limit'
    except ResourceLimit as exc:reason=str(exc)
    if weighted:stats.update(weighted_calls=weighted.calls,weighted_cache_hits=weighted.hits,weighted_edge_checks=weighted.edge_checks)
    if lower>best:raise RuntimeError('byte lower bound exceeded audited incumbent')
    curves=output_curves(x,ys,paths,names);base['curves']=curves;blob=encode_bytes(base)
    if len(blob)!=H+best:raise RuntimeError('byte objective mismatch')
    optimal=lower==best and best_audit['valid'] is True
    return {**base,'mode':mode,'method':method,'starts':starts,'validity':best_audit['validity'],'audit_status':best_audit['validity'],'audit':best_audit,
            'status':'complete' if optimal or mode=='fast' and reason=='fast_complete' else 'unknown','reason':reason,
            'optimal':optimal,'optimality':'optimal' if optimal else 'unknown','certificate_scope':'CG05 shared_events_fixed, full input, strict relations, raw file only',
            'lower_bound':H+lower,'upper_bound':H+best,'absolute_gap':best-lower,'relative_gap':(best-lower)/(H+best),
            'bound_units':'encoded_bytes','header_bytes':H,'file_bytes':len(blob),'total_vertices':sum(map(len,paths)),
            'per_curve_vertices':list(map(len,paths)),'union_timestamps':len(set().union(*map(set,paths))),
            'stats':stats,'timing_seconds':{'original_valid':first_original if best_audit['valid'] else None,'first_nontrivial':first_compressed,
                'audit':audit_seconds,'end_to_end':time.perf_counter()-start}}
