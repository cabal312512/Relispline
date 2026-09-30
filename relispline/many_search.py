"""Joint independent-grid strict optimization: CBS and geometric witness cuts.

Complete single-line graphs, exact continuous conflicts, finite ban-set search.
No claim of polynomial high-level complexity or novel CBS framework.
"""
from bisect import bisect_right
from fractions import Fraction as Q
import heapq
import math
import numbers
import sys
import time
import numpy as np
from .many_input import validate_many,output_curves
from .many_graph import ShapeGraph,ResourceLimit
from .many_conflicts import Conflicts,CutIndex,scalar_cut,split_rules,witness_json
from .sweep import _Index,_stats,_relation_row,_Deadline,_check_deadline

def _cost(paths,component=None):return sum(len(paths[c]) for c in (range(len(paths)) if component is None else component))

def _components(p,pairs):
    todo=set(range(p));out=[]
    while todo:
        stack=[min(todo)];found=set(stack);todo.remove(stack[0])
        while stack:
            c=stack.pop()
            for a,b in pairs:
                other=b if a==c else a if b==c else None
                if other in todo:todo.remove(other);found.add(other);stack.append(other)
        out.append(tuple(sorted(found)))
    return out

def _margins(graphs,eps,pairs):
    removed=[];active=[]
    for a,b in pairs:
        radius=Q(eps[a])+Q(eps[b]);d=[u-v for u,v in zip(graphs[a].qy,graphs[b].qy)]
        if min(d)>radius:removed.append({'pair':[a,b],'sign':1,'minimum_margin_exact':str(min(d)-radius)})
        elif max(d)<-radius:removed.append({'pair':[a,b],'sign':-1,'minimum_margin_exact':str(-max(d)-radius)})
        else:active.append((a,b))
    return tuple(active),removed

def _common(graphs,ys,eps,pairs,backend,deadline):
    n=graphs[0].n;p=len(graphs);x=graphs[0].x
    indexes=[_Index(x,ys[a],ys[b],0) for a,b in pairs]
    stats=[_stats(n,backend) for _ in pairs];dist=np.full(n,n+1,dtype=np.int32);parent=np.full(n,-1,dtype=np.int32);dist[0]=1
    for i in range(n-1):
        _check_deadline(deadline)
        ends=graphs[0].rows[i]
        for g in graphs[1:]:ends=np.intersect1d(ends,g.rows[i],assume_unique=True)
        mask=np.zeros(n-i-1,dtype=bool);mask[ends-i-1]=True
        for index,st in zip(indexes,stats):
            mask=_relation_row(index,i,mask,st,backend,deadline)
            if not np.any(mask):break
        ends=np.flatnonzero(mask)+i+1;better=ends[dist[ends]>dist[i]+1];dist[better]=dist[i]+1;parent[better]=i
    path=[n-1]
    while path[-1]:path.append(int(parent[path[-1]]))
    path=tuple(reversed(path));return tuple(path for _ in range(p)),stats

def _local_delete(seed,graphs,conflicts,deadline):
    paths=[list(v) for v in seed];accepted=attempts=passes=0;done=False
    try:
        changed=True
        while changed:
            changed=False;passes+=1
            for c in range(len(paths)):
                k=1
                while k<len(paths[c])-1:
                    _check_deadline(deadline);i,j=paths[c][k-1],paths[c][k+1];attempts+=1
                    legal=graphs[c].edge_id(i,j) is not None
                    if legal:
                        for a,b in conflicts.pairs:
                            other=b if a==c else a if b==c else None
                            if other is None:continue
                            idx=paths[other];z=max(0,bisect_right(idx,i)-1)
                            while z<len(idx)-1 and idx[z]<=j:
                                if conflicts.edge_pair(c,(i,j),other,(idx[z],idx[z+1])) is not None:legal=False;break
                                z+=1
                            if not legal:break
                    if legal:del paths[c][k];changed=True;accepted+=1
                    else:k+=1
        done=True
    except _Deadline:pass
    return tuple(tuple(v) for v in paths),{'complete':done,'deletions':accepted,'attempts':attempts,'passes':passes}

def _search_component(component,root,incumbent,graphs,conflicts,mode,deadline,max_nodes,state_limit,stats,cuts):
    pairs=tuple((a,b) for a,b in conflicts.pairs if a in component and b in component)
    lower=_cost(root,component);best=incumbent;upper=_cost(best,component)
    if not pairs:return root,lower,True
    constraints=tuple(0 for _ in graphs);serial=0;queue=[(lower,serial,constraints,root)];seen={constraints};memory=256
    active=None;reason='search_exhausted'
    try:
        while queue:
            _check_deadline(deadline)
            if stats['expanded']>=max_nodes:reason='node_limit';break
            cost,_,bans,paths=heapq.heappop(queue);active=cost
            if cost>=upper:active=None;continue
            stats['expanded']+=1
            w=conflicts.first(paths,pairs)
            if w is None:
                best=paths;upper=cost;active=None
                # This node has minimum remaining cost; all children of earlier
                # nodes were generated before the next heap pop.
                return best,upper,True
            branches=[];then=time.perf_counter()
            if mode=='cbs':
                a,e,b,f,*_=w
                branches=[(a,1<<graphs[a].edge_id(*e)),(b,1<<graphs[b].edge_id(*f))]
            else:
                for c,t,theta,op in split_rules(w):
                    extra,tested=cuts[c].cut(t,theta,op,deadline) if mode=='witness_indexed' else scalar_cut(graphs[c],t,theta,op,deadline)
                    stats['cut_edges_tested']+=tested;branches.append((c,extra))
            stats['cut_seconds']+=time.perf_counter()-then
            for c,extra in branches:
                _check_deadline(deadline)
                newmask=bans[c]|extra
                if newmask==bans[c]:raise RuntimeError('A split did not exclude its selected edge')
                new=list(bans);new[c]=newmask;key=tuple(new)
                if key in seen:stats['duplicate_states']+=1;continue
                # Conservative resident-tree allowance, including a full changed
                # path. Pure query caches have independent fixed limits.
                size=sys.getsizeof(newmask)+256+len(graphs)*8+36*graphs[c].n
                if memory+size>state_limit:raise ResourceLimit('constraint_tree_memory_limit')
                memory+=size;seen.add(key);stats['generated']+=1
                repl=graphs[c].shortest(newmask,deadline)
                if repl is None:continue
                child=list(paths);child[c]=repl;child=tuple(child);newcost=cost-len(paths[c])+len(repl)
                if newcost>=upper:continue
                serial+=1;heapq.heappush(queue,(newcost,serial,key,child))
            active=None
            stats['peak_open_nodes']=max(stats['peak_open_nodes'],len(queue));stats['peak_state_allowance_bytes']=max(stats['peak_state_allowance_bytes'],memory)
        if not queue and active is None:return best,upper,True
    except _Deadline:reason='time_limit'
    except ResourceLimit as exc:reason=str(exc)
    stats['stop_reasons'].append(reason)
    # The popped but unfinished parent still represents ungenerated children.
    bound=min([upper]+([queue[0][0]] if queue else [])+([active] if active is not None else []))
    return best,max(lower,bound),False

def solve_many(x,series,epsilon,*,relations='all',names=None,representation='independent_original',method='witness_search',
               backend='filtered',time_limit=None,max_nodes=2000,graph_memory_bytes=256*1024**2,state_memory_bytes=64*1024**2,
               margin=None,decompose=None,incumbent=None,local_seed=True):
    start=time.perf_counter()
    if method not in ('cbs','cbs_enhanced','witness_scalar','witness_search','local','common_exact'):raise ValueError('invalid many-curve method')
    if representation not in ('independent_original','common_original'):raise ValueError('invalid representation')
    if representation=='common_original' and method not in ('common_exact','cbs_enhanced','witness_search'):raise ValueError('common representation uses common_exact')
    if representation=='independent_original' and method=='common_exact':raise ValueError('common_exact requires common_original')
    if backend not in ('filtered','fraction'):raise ValueError('backend must be filtered or fraction')
    for name,value,minimum in [('max_nodes',max_nodes,0),('graph_memory_bytes',graph_memory_bytes,0),('state_memory_bytes',state_memory_bytes,0)]:
        if isinstance(value,(bool,np.bool_)) or not isinstance(value,numbers.Integral) or value<minimum:raise ValueError(f'invalid {name}')
    if time_limit is not None:
        if isinstance(time_limit,(bool,np.bool_)) or not isinstance(time_limit,numbers.Real) or not math.isfinite(float(time_limit)) or time_limit<0:raise ValueError('invalid time_limit')
        time_limit=float(time_limit)
    deadline=None if time_limit is None else start+time_limit
    if margin is not None and not isinstance(margin,bool):raise ValueError('margin must be boolean')
    if decompose is not None and not isinstance(decompose,bool):raise ValueError('decompose must be boolean')
    if not isinstance(local_seed,bool):raise ValueError('local_seed must be boolean')
    use_margin=(method!='cbs') if margin is None else margin
    use_decompose=(method!='cbs') if decompose is None else decompose
    x,ys,eps,pairs,names=validate_many(x,series,epsilon,relations,names);p=len(ys);n=len(x)
    full=tuple(tuple(range(n)) for _ in ys);best=full;lower=2*p;optimal=False;reason='time_limit';graphs=[];conflicts=None;cuts=[]
    stats={'expanded':0,'generated':0,'duplicate_states':0,'peak_open_nodes':0,'peak_state_allowance_bytes':0,'cut_seconds':0.0,'cut_edges_tested':0,
           'graph_seconds':0.0,'common_seed_seconds':0.0,'local_seconds':0.0,'margin_seconds':0.0,'stop_reasons':[],
           'margin_enabled':use_margin,'decomposition_enabled':use_decompose,'first_conflict':None,'shape_margin_certificates':[],
           'components':[],'local_starts':[]}
    stats.update(local_seed_enabled=local_seed,local_seed_seconds=0.0)
    if incumbent is not None:
        from .many_audit import audit_many
        check=audit_many({'x':x,'series':ys,'names':names},incumbent,epsilon=eps,relations=pairs)
        if not check['valid']:raise ValueError('incumbent failed independent audit')
        if representation=='common_original' and not check['common_indices_contract']:raise ValueError('common incumbent needs a common grid')
        curves=incumbent['curves'] if isinstance(incumbent,dict) else incumbent
        best=tuple(tuple(int(np.searchsorted(x,t)) for t in c['x']) for c in curves)
    try:
        _check_deadline(deadline);then=time.perf_counter()
        for y,e in zip(ys,eps):
            remaining=graph_memory_bytes-sum(g.array_bytes for g in graphs)
            graphs.append(ShapeGraph(x,y,e,backend,deadline,remaining))
        stats['graph_seconds']=time.perf_counter()-then
        then=time.perf_counter();active=pairs
        if use_margin:active,stats['shape_margin_certificates']=_margins(graphs,eps,pairs)
        stats['margin_seconds']=time.perf_counter()-then
        conflicts=Conflicts(graphs,active,deadline)
        if method=='witness_search':cuts=[CutIndex(g) for g in graphs]
        if representation=='common_original':
            best,common_stats=_common(graphs,ys,eps,active,backend,deadline);lower=_cost(best);optimal=True;reason='common_graph_complete'
        else:
            root=tuple(g.shortest(0,deadline) for g in graphs);lower=_cost(root)
            first=conflicts.first(root);stats['first_conflict']=witness_json(first)
            if first is None and method!='local':best=root;optimal=True;reason='independent_relaxation_attained'
            else:
                then=time.perf_counter();common,_=_common(graphs,ys,eps,active,backend,deadline)
                if _cost(common)<_cost(best):best=common
                stats['common_seed_seconds']=time.perf_counter()-then
                if method=='local':
                    from .many_audit import audit_many
                    then=time.perf_counter()
                    checked=audit_many({'x':x,'series':ys,'names':names},output_curves(x,ys,common,names),epsilon=eps,relations=pairs)
                    if not checked['valid']:raise RuntimeError('common local seed failed whole-output audit')
                    for tag,seed in [('all_original_points',full),('audited_common_exact',common)]:
                        candidate,stage=_local_delete(seed,graphs,conflicts,deadline)
                        stats['local_starts'].append({'start':tag,**stage})
                        if _cost(candidate)<_cost(best):best=candidate
                    stats['local_seconds']=time.perf_counter()-then
                    optimal=_cost(best)==lower
                    reason='relaxation_bound_attained' if optimal else 'local_complete' if all(s['complete'] for s in stats['local_starts']) else 'time_limit'
                else:
                    if local_seed:
                        # The same bounded, validity-preserving incumbent repair
                        # is supplied to ordinary/enhanced CBS and both witnesses.
                        # It changes upper bounds only, never low-level lower bounds.
                        then=time.perf_counter()
                        allowance=.25 if deadline is None else min(.25,max(0,deadline-then)/5)
                        seed,stage=_local_delete(common,graphs,conflicts,then+allowance)
                        if _cost(seed)<_cost(best):best=seed
                        stats['local_seed_seconds']=time.perf_counter()-then
                        stats['local_starts'].append({'start':'common_incumbent_repair','allowance_seconds':allowance,**stage})
                    components=_components(p,active) if use_decompose else [tuple(range(p))];stats['components']=[list(c) for c in components]
                    bounds=[_cost(root,c) for c in components];certified=[]
                    for k,component in enumerate(components):
                        mode='witness_indexed' if method=='witness_search' else 'witness' if method=='witness_scalar' else 'cbs'
                        result,lb,done=_search_component(component,root,best,graphs,conflicts,mode,deadline,max_nodes,state_memory_bytes,stats,cuts)
                        updated=list(best)
                        for c in component:updated[c]=result[c]
                        best=tuple(updated);bounds[k]=lb;certified.append(done);lower=sum(bounds)
                        if not done:break
                    optimal=len(certified)==len(components) and all(certified)
                    reason='constraint_search_complete' if optimal else stats['stop_reasons'][-1] if stats['stop_reasons'] else 'resource_limit'
    except _Deadline:reason='time_limit'
    except ResourceLimit as exc:reason=str(exc)
    stats['graphs']=[{'edges':g.edge_count,'array_bytes':g.array_bytes,'shape_stats':g.stats,'low_level_calls':g.shortest_calls,
                      'low_level_cache_hits':g.shortest_cache_hits,'low_level_seconds':g.shortest_seconds} for g in graphs]
    if conflicts:stats.update(conflict_edge_pairs=conflicts.tests,conflict_cache_hits=conflicts.hits,conflict_seconds=conflicts.seconds)
    stats['cut_indexes']=[{'builds':c.builds,'hits':c.hits,'fallbacks':c.fallbacks,'evictions':c.evictions,'resident_allowance_bytes':c.used} for c in cuts]
    if optimal:lower=_cost(best)
    complete=optimal or reason=='local_complete'
    return {'indices':[list(path) for path in best],'total_vertices':_cost(best),'lower_bound':lower,'upper_bound':_cost(best),
            'absolute_gap':_cost(best)-lower,'relative_gap':(_cost(best)-lower)/_cost(best),'bound_units':'total_vertices',
            'optimal':optimal,'optimality':'optimal' if optimal else 'unknown','status':'complete' if complete else 'unknown','reason':reason,
            'requested_mode':'independent_strict' if representation=='independent_original' else 'common_strict_many',
            'effective_mode':'independent_strict' if representation=='independent_original' else 'common_strict_many','fallback_to_old_mode':False,
            'method':method,'representation':representation,'protected_relations':[list(v) for v in pairs],'epsilon':list(eps),
            'stats':stats,'algorithm_seconds':time.perf_counter()-start}
