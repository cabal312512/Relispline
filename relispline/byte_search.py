"""Complete weighted paths, byte best responses and use/non-use search.

The joint search partitions vertex membership, including conflict-free nodes.
It makes no decomposition along the geometric relation graph.
"""
from bisect import bisect_left,bisect_right
from collections import OrderedDict
import heapq,time
import numpy as np
from .sweep import _Deadline,_check_deadline
from .many_graph import ShapeGraph,ResourceLimit
from .many_conflicts import Conflicts
from .many_input import output_curves
from .byte_audit import audit_bytes

def payload(paths):return 8*sum(map(len,paths))+13*len(set().union(*map(set,paths)))

class WeightedPaths:
    def __init__(self,graphs,deadline,cache=True,cache_bytes=8*1024**2,vectorized=True):
        self.graphs=graphs;self.deadline=deadline;self.cache_enabled=cache;self.limit=cache_bytes;self.cache=OrderedDict();self.used=0
        self.calls=0;self.hits=0;self.edge_checks=0
        self.vectorized=vectorized
    def shortest(self,c,weights,on=0,off=0,allowed=None):
        self.calls+=1;key=(c,tuple(weights),on,off)
        if allowed is None and key in self.cache:self.hits+=1;self.cache.move_to_end(key);return self.cache[key][0]
        g=self.graphs[c];n=g.n;dist=[None]*n;parent=[-1]*n
        if on&off or off&((1<<(n-1))|1):return None
        dist[0]=weights[0];required=[i for i in range(1,n) if on>>i&1];required.append(n-1)
        # Revision 1: relax complete dense rows with integer array operations.
        # Sparse rows retain scalar operations; both preserve first-parent ties.
        dense=self.vectorized and allowed is None and g.edge_count>8*n
        if dense:
            infinity=2**60;dist=np.full(n,infinity,dtype=np.int64);parent=np.full(n,-1,dtype=np.int32);dist[0]=weights[0]
            ww=np.asarray(weights,dtype=np.int64);permitted=np.asarray([not(off>>j&1) for j in range(n)])
            for i,row in enumerate(g.rows[:-1]):
                _check_deadline(self.deadline)
                if dist[i]==infinity or not permitted[i]:continue
                stop=required[bisect_right(required,i)];ends=row[:np.searchsorted(row,stop,side='right')];ends=ends[permitted[ends]]
                self.edge_checks+=len(ends);better=ends[dist[ends]>dist[i]+ww[ends]];dist[better]=dist[i]+ww[better];parent[better]=i
            dist=[None if v==infinity else int(v) for v in dist]
        for i,row in enumerate(g.rows[:-1]):
            if dense:break
            _check_deadline(self.deadline)
            if dist[i] is None or off>>i&1:continue
            stop=required[bisect_right(required,i)] if i<n-1 else n-1
            for j0 in row:
                j=int(j0)
                if j>stop:break
                if off>>j&1:continue
                self.edge_checks+=1
                if self.edge_checks%128==0:_check_deadline(self.deadline)
                value=dist[i]+weights[j]
                if dist[j] is not None and dist[j]<=value:continue
                if allowed is not None and not allowed(i,j):continue
                dist[j]=value;parent[j]=i
        answer=None
        if dist[-1] is not None:
            path=[n-1]
            while path[-1]:path.append(int(parent[path[-1]]))
            answer=(dist[-1],tuple(reversed(path)))
        if allowed is None and self.cache_enabled:
            size=256+n*40+(on.bit_length()+off.bit_length())//8+(len(answer[1])*36 if answer else 0)
            if size<=self.limit:
                while self.cache and self.used+size>self.limit:
                    _,(_,old)=self.cache.popitem(last=False);self.used-=old
                self.cache[key]=(answer,size);self.used+=size
        return answer

def fast_blocks(x,ys,eps,pairs,names,deadline,block_size=32):
    """Common recursive closed-interval chords. Completed blocks are retained."""
    n=len(x);paths=[[0] for _ in ys];tests=0;completed=0
    def simplify(lo,hi):
        nonlocal tests
        _check_deadline(deadline)
        if hi-lo<=1:return [lo,hi]
        bx=x[lo:hi+1];by=[y[lo:hi+1] for y in ys];ids=[[0,hi-lo] for _ in ys]
        curves=output_curves(bx,by,ids,names);tests+=1
        a=audit_bytes({'x':bx,'series':by,'names':names},curves,epsilon=eps,relations=pairs,deadline=deadline)
        if a['valid'] is None:raise _Deadline()
        if a['valid']:return [lo,hi]
        mid=(lo+hi)//2;return simplify(lo,mid)[:-1]+simplify(mid,hi)
    try:
        for lo in range(0,n-1,block_size):
            hi=min(n-1,lo+block_size);part=simplify(lo,hi)
            for path in paths:path.extend(part[1:])
            completed=hi
    except _Deadline:pass
    for path in paths:path.extend(range(completed+1,n))
    return tuple(map(tuple,paths)),{'block_tests':tests,'block_last_completed_index':completed,'block_size':block_size}

def fast_local_blocks(x,ys,eps,pairs,names,deadline,block_size=32,memory_bytes=16*1024**2,incumbent=None):
    """Revision 2: reuse complete small graphs; permit separate retained grids.

    Every accepted block is independently audited on its closed interval. A
    timeout discards the unfinished block and retains the original suffix.
    This is a restricted-block feasible seed, never a global lower bound.
    """
    from .many_search import _common,_local_delete,_margins
    n=len(x);p=len(ys);paths=[[0] for _ in ys];completed=0;blocks=0;vertices_saved=0
    if incumbent is None:incumbent=tuple(tuple(range(n)) for _ in ys)
    try:
        for lo in range(0,n-1,block_size):
            _check_deadline(deadline);hi=min(n-1,lo+block_size);bx=x[lo:hi+1];by=[y[lo:hi+1] for y in ys]
            graphs=[ShapeGraph(bx,y,e,'filtered',deadline,memory_bytes//p) for y,e in zip(by,eps)]
            active,_=_margins(graphs,eps,pairs);conflicts=Conflicts(graphs,active,deadline)
            common,_=_common(graphs,by,eps,active,'filtered',deadline)
            if payload(common)==16*p+26:
                best=common
            else:
                a,_=_local_delete(common,graphs,conflicts,deadline)
                full=tuple(tuple(range(hi-lo+1)) for _ in ys)
                b,_=_local_delete(full,graphs,conflicts,deadline)
                previous=tuple(tuple(i-lo for i in path if lo<=i<=hi) for path in incumbent)
                best=min((previous,common,a,b),key=payload)
            out=output_curves(bx,by,best,names)
            check=audit_bytes({'x':bx,'series':by,'names':names},out,epsilon=eps,relations=pairs,deadline=deadline)
            if check['valid'] is None:raise _Deadline()
            if not check['valid']:raise RuntimeError('fast block audit failed')
            for c,path in enumerate(paths):path.extend(lo+i for i in best[c][1:])
            completed=hi;blocks+=1;vertices_saved+=p*(hi-lo+1)-sum(map(len,best))
    except (_Deadline,ResourceLimit):pass
    for c,path in enumerate(paths):path.extend(i for i in incumbent[c] if i>completed)
    return tuple(map(tuple,paths)),{'block_engine':'local','block_count':blocks,'block_last_completed_index':completed,'block_size':block_size,'block_vertices_saved':vertices_saved}

def byte_best_response(paths,weighted,conflicts,accept,deadline,max_sweeps=8):
    p=len(paths);paths=tuple(paths);sweeps=0;changed_count=0;ties=0;converged=False
    for sweep in range(max_sweeps):
        changed=False;sweeps+=1
        for c in range(p):
            _check_deadline(deadline);others=set().union(*(set(paths[d]) for d in range(p) if d!=c))
            weights=[8+(0 if j in others else 13) for j in range(weighted.graphs[c].n)]
            neighbors=[b if a==c else a for a,b in conflicts.pairs if a==c or b==c]
            def allowed(i,j):
                for d in neighbors:
                    ids=paths[d];left=max(0,bisect_right(ids,i)-1);right=bisect_left(ids,j)
                    for k in range(left,min(len(ids)-1,right+1)):
                        if conflicts.edge_pair(c,(i,j),d,(ids[k],ids[k+1])) is not None:return False
                return True
            answer=weighted.shortest(c,weights,allowed=allowed)
            if answer is None:raise RuntimeError('complete best response lost its feasible incumbent')
            new=tuple(answer[1] if d==c else paths[d] for d in range(p));old_cost=payload(paths);new_cost=payload(new)
            if new_cost>old_cost:raise RuntimeError('weighted best response increased exact cost')
            if new_cost==old_cost:ties+=1
            # Strict improvement avoids tie cycling; the conditional minimizer
            # is still computed exactly, including paths with more vertices.
            if new_cost<old_cost and accept(new):paths=new;changed=True;changed_count+=1
        if not changed:converged=True;break
    return paths,{'br_sweeps':sweeps,'br_improvements':changed_count,'br_ties':ties,'br_converged':converged}

def joint_search(paths,weighted,conflicts,accept,deadline,max_nodes=2000,prices=True,branch=True,state_memory_bytes=32*1024**2):
    p=len(paths);n=weighted.graphs[0].n;full=(1<<n)-1;endpoints=1|(1<<(n-1))
    serial=0;expanded=0;generated=0;price_evaluations=0;best=payload(paths);inc=paths
    root_on=(endpoints,)*p;root_off=(0,)*p
    def bound(on,off):
        nonlocal price_evaluations
        mins=[weighted.shortest(c,[1]*n,on[c],off[c]) for c in range(p)]
        if any(v is None for v in mins):return None
        lengths=[v[0] for v in mins];lb=8*sum(lengths)+13*max(lengths);chosen=tuple(v[1] for v in mins)
        if prices:
            lam=[[13]*n for _ in range(p)]  # units 1/p, exact column sum 13*p
            for iteration in range(3):
                results=[weighted.shortest(c,[8*p+q for q in lam[c]],on[c],off[c]) for c in range(p)]
                price_evaluations+=1
                value=(sum(v[0] for v in results)+p-1)//p
                if value>=lb:lb=value;chosen=tuple(v[1] for v in results)
                used=[set(v[1]) for v in results]
                # Exact feasible dual ascent heuristic: move one unit of
                # allocated cost from unused to used curves in each column.
                for j in range(n):
                    receivers=[c for c in range(p) if j in used[c]];donors=[c for c in range(p) if j not in used[c] and lam[c][j]]
                    if receivers:
                        for k,c in enumerate(donors):lam[c][j]-=1;lam[receivers[k%len(receivers)]][j]+=1
            assert all(sum(lam[c][j] for c in range(p))==13*p and all(lam[c][j]>=0 for c in range(p)) for j in range(n))
        return lb,chosen
    queue=[];pending=16*p+26;reason='complete';initial=None
    try:
        root=bound(root_on,root_off);initial=root[0];heapq.heappush(queue,(root[0],serial,root_on,root_off,root[1]));pending=None;generated=1
        while queue:
            _check_deadline(deadline)
            if queue[0][0]>=best:queue.clear();break
            if expanded>=max_nodes:reason='node_limit';break
            if len(queue)*(1024+p*(n//4+128))>state_memory_bytes:reason='state_memory_limit';break
            lb,_,on,off,candidate=heapq.heappop(queue);pending=lb;expanded+=1
            w=conflicts.first(candidate)
            if w is None and payload(candidate)<best and accept(candidate):best=payload(candidate);inc=candidate
            if lb>=best:pending=None;continue
            if not branch:reason='cost_branch_disabled';break
            free=[full&~(on[c]|off[c]) for c in range(p)]
            if not any(free):pending=None;continue
            # Geometric witnesses guide a variable, not an unsound geometric
            # termination condition. Both membership choices cover the parent.
            choice=None
            if w is not None:
                for c,e in [(w[0],w[1]),(w[2],w[3])]:
                    candidates=free[c]&(((1<<e[1])-1)^((1<<(e[0]+1))-1))
                    if candidates:choice=(c,(candidates&-candidates).bit_length()-1);break
            if choice is None:
                uses=[set(v) for v in candidate];union=set().union(*uses)
                options=[(0 if j in union and sum(j in u for u in uses)<p else 1,j,c) for c in range(p) for j in range(1,n-1) if free[c]>>j&1]
                _,j,c=min(options);choice=c,j
            c,j=choice;bit=1<<j
            for yes in [True,False]:
                oo=list(on);ff=list(off)
                if yes:oo[c]|=bit
                else:ff[c]|=bit
                child=bound(tuple(oo),tuple(ff))
                if child is not None and child[0]<best:
                    serial+=1;generated+=1;heapq.heappush(queue,(child[0],serial,tuple(oo),tuple(ff),child[1]))
            pending=None
    except _Deadline:reason='time_limit'
    lower=min([best,*([queue[0][0]] if queue else []),*([pending] if pending is not None else [])])
    return inc,lower,{'expanded':expanded,'generated':generated,'price_evaluations':price_evaluations,'root_lower_bound':initial,'pending_parent_lower_bound':pending,'reason':reason,'frontier_nodes':len(queue)}
