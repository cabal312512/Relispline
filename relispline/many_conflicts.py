"""Search-only strict conflict witnesses, separate from whole-output auditing."""
from collections import OrderedDict
from bisect import bisect_left,bisect_right
from fractions import Fraction as Q
import time
import numpy as np
from .sweep import _check_deadline

def sign(v):return int(v>0)-int(v<0)

class Conflicts:
    def __init__(self,graphs,pairs,deadline=None,cache_limit=8192):
        self.graphs=graphs;self.pairs=tuple(pairs);self.deadline=deadline
        self.cache=OrderedDict();self.cache_limit=cache_limit
        self.tests=0;self.hits=0;self.seconds=0.0
        self.differences={pair:tuple(a-b for a,b in zip(graphs[pair[0]].qy,graphs[pair[1]].qy)) for pair in pairs}

    def edge_pair(self,a,e,b,f):
        if a>b:a,b,e,f=b,a,f,e
        key=(a,*e,b,*f)
        if key in self.cache:self.hits+=1;self.cache.move_to_end(key);return self.cache[key]
        start=time.perf_counter();self.tests+=1
        try:
            ga,gb=self.graphs[a],self.graphs[b];lo=max(e[0],f[0]);hi=min(e[1],f[1]);w=None
            if lo<=hi:
                d=self.differences[a,b]
                for k in range(lo,hi+1):
                    if (k-lo)%32==0:_check_deadline(self.deadline)
                    t=ga.qx[k];u=ga.edge_value(*e,t);v=gb.edge_value(*f,t)
                    if sign(u-v)!=sign(d[k]):w=(a,e,b,f,t,sign(d[k]),u,v);break
                    if k<hi and d[k]*d[k+1]<0:
                        t=(d[k+1]*ga.qx[k]-d[k]*ga.qx[k+1])/(d[k+1]-d[k])
                        u=ga.edge_value(*e,t);v=gb.edge_value(*f,t)
                        if u!=v:w=(a,e,b,f,t,0,u,v);break
            if self.cache_limit:
                if len(self.cache)>=self.cache_limit:self.cache.popitem(last=False)
                self.cache[key]=w
            return w
        finally:self.seconds+=time.perf_counter()-start

    def pair_paths(self,a,ia,b,ib):
        i=j=0
        while i<len(ia)-1 and j<len(ib)-1:
            e=(ia[i],ia[i+1]);f=(ib[j],ib[j+1]);w=self.edge_pair(a,e,b,f)
            if w is not None:return w
            if e[1]<=f[1]:i+=1
            if f[1]<=e[1]:j+=1
        return None

    def first(self,paths,pairs=None):
        for a,b in self.pairs if pairs is None else pairs:
            w=self.pair_paths(a,paths[a],b,paths[b])
            if w is not None:return w
        return None

def split_rules(w):
    a,e,b,f,t,s,u,v=w;theta=(u+v)/2
    if s>0:ops=('>','<')
    elif s<0:ops=('<','>')
    elif u<v:ops=('>=','<=')
    else:ops=('<=','>=')
    return ((a,t,theta,ops[0]),(b,t,theta,ops[1]))

def accepts(value,threshold,op):
    if op=='>':return value>threshold
    if op=='<':return value<threshold
    if op=='>=':return value>=threshold
    if op=='<=':return value<=threshold
    raise ValueError('invalid cut operator')

def scalar_cut(graph,t,theta,op,deadline):
    """Initial production witness cut, deliberately retained for profile/ablation."""
    bans=0;tested=0
    for i,row in enumerate(graph.rows[:-1]):
        _check_deadline(deadline)
        if graph.qx[i]>t:break
        for position,j0 in enumerate(row):
            j=int(j0)
            if graph.qx[j]<t:continue
            if tested%64==0:_check_deadline(deadline)
            tested+=1
            if not accepts(graph.edge_value(i,j,t),theta,op):bans|=1<<(graph.offsets[i]+position)
    return bans,tested

class CutIndex:
    """Bounded exact value-order indexes, independently owned by each curve.

    At a fixed time, edge values do not depend on the search node or threshold.
    Sorting them once makes every later half-space cut an order-range query.
    Eviction and the scalar fallback change cost only, never the branch sets.
    """
    def __init__(self,graph,byte_limit=4*1024**2):
        self.graph=graph;self.limit=byte_limit;self.used=0;self.cache=OrderedDict()
        self.builds=0;self.hits=0;self.fallbacks=0;self.evictions=0

    def cut(self,t,theta,op,deadline):
        g=self.graph;_check_deadline(deadline)
        if t in self.cache:
            self.hits+=1;self.cache.move_to_end(t);values,ids,covered,size=self.cache[t];tested=0
        else:
            first_end=bisect_left(g.qx,t);last_start=min(bisect_right(g.qx,t),g.n-1)
            spans=[];count=0
            for i in range(last_start):
                pos=int(np.searchsorted(g.rows[i],first_end));spans.append((i,pos));count+=len(g.rows[i])-pos
            # Includes Python Fraction numerators/denominators, order records,
            # sort workspace and bitmask. Actual rational storage is checked below.
            estimate=count*384+(g.edge_count+7)//8+512
            if estimate>self.limit:
                self.fallbacks+=1;return scalar_cut(g,t,theta,op,deadline)
            records=[];tested=0
            for i,pos in spans:
                for k in range(pos,len(g.rows[i])):
                    if tested%64==0:_check_deadline(deadline)
                    records.append((g.edge_value(i,int(g.rows[i][k]),t),g.offsets[i]+k));tested+=1
            records.sort();values=tuple(v for v,_ in records);ids=np.asarray([j for _,j in records],dtype=np.int64)
            covered=self._bits(ids);size=estimate
            # Huge exact integers need more than the ordinary 384-byte allowance.
            size+=sum(max(0,(v.numerator.bit_length()+v.denominator.bit_length()+7)//8-128) for v in values)
            if size<=self.limit:
                while self.cache and self.used+size>self.limit:
                    _,entry=self.cache.popitem(last=False);self.used-=entry[3];self.evictions+=1
                self.cache[t]=(values,ids,covered,size);self.used+=size
            self.builds+=1
        if op=='>':k=bisect_right(values,theta);prefix=True
        elif op=='>=':k=bisect_left(values,theta);prefix=True
        elif op=='<':k=bisect_left(values,theta);prefix=False
        elif op=='<=':k=bisect_right(values,theta);prefix=False
        else:raise ValueError('invalid cut operator')
        _check_deadline(deadline)
        # Complement the shorter order range inside the covered-edge universe.
        left=self._bits(ids[:k]) if k<=len(ids)-k else covered^self._bits(ids[k:])
        return (left if prefix else covered^left),tested

    def _bits(self,ids):
        if not len(ids):return 0
        packed=np.zeros((self.graph.edge_count+7)//8,dtype=np.uint8)
        np.bitwise_or.at(packed,ids>>3,(1<<(ids&7)).astype(np.uint8))
        return int.from_bytes(packed.tobytes(),'little')

def witness_json(w):
    if w is None:return None
    a,e,b,f,t,s,u,v=w
    def display(q):
        try:return float(q)
        except OverflowError:return None
    return {'curves':[a,b],'edges':[list(e),list(f)],'x':display(t),'x_exact':str(t),'original_sign':s,
            'selected_values_exact':[str(u),str(v)],'selected_sign':sign(u-v),'threshold_exact':str((u+v)/2)}
