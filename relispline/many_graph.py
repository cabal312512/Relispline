"""Complete shape graphs and constrained exact single-curve shortest paths."""
from collections import OrderedDict
from fractions import Fraction as Q
from types import SimpleNamespace
import time
import numpy as np
from .sweep import _stats,_filtered_shape_row,_fraction_shape_row,_check_deadline,_Deadline

class ResourceLimit(Exception):
    pass

class ShapeGraph:
    def __init__(self,x,y,epsilon,backend,deadline,byte_limit):
        self.n=len(x);self.x=x;self.y=y
        self.qx=tuple(Q(float(v)) for v in x);self.qy=tuple(Q(float(v)) for v in y)
        self.rows=[];self.offsets=[0];self.stats=_stats(self.n,backend);used=0
        view=SimpleNamespace(n=self.n,x=x,a=y,b=y,qx=self.qx,qa=self.qy,qb=self.qy,qe=Q(epsilon))
        row_function=_filtered_shape_row if backend=='filtered' else _fraction_shape_row
        for i in range(self.n-1):
            _check_deadline(deadline)
            row=(np.flatnonzero(row_function(view,i,self.stats,deadline))+i+1).astype(np.int32)
            used+=row.nbytes+128
            if used>byte_limit:raise ResourceLimit('shape_graph_memory_limit')
            self.rows.append(row);self.offsets.append(self.offsets[-1]+len(row))
        self.rows.append(np.empty(0,dtype=np.int32));self.edge_count=self.offsets[-1]
        self.array_bytes=used;self.path_cache=OrderedDict();self.cache_bytes=0
        self.shortest_calls=0;self.shortest_cache_hits=0;self.shortest_seconds=0.0

    def edge_id(self,i,j):
        row=self.rows[i];pos=int(np.searchsorted(row,j))
        return self.offsets[i]+pos if pos<len(row) and row[pos]==j else None

    def shortest(self,bans=0,deadline=None,cache_limit=4*1024**2):
        if bans in self.path_cache:
            self.shortest_cache_hits+=1;self.path_cache.move_to_end(bans);return self.path_cache[bans][0]
        start=time.perf_counter();self.shortest_calls+=1
        try:
            n=self.n;dist=np.full(n,n+1,dtype=np.int32);parent=np.full(n,-1,dtype=np.int32);dist[0]=1
            for i,ends in enumerate(self.rows[:-1]):
                if i%32==0:_check_deadline(deadline)
                if dist[i]>n or not len(ends):continue
                blocked=(bans>>self.offsets[i])&((1<<len(ends))-1) if bans else 0
                if blocked:
                    bits=np.unpackbits(np.frombuffer(blocked.to_bytes((len(ends)+7)//8,'little'),dtype=np.uint8),bitorder='little')[:len(ends)]
                    ends=ends[bits==0]
                better=ends[dist[ends]>dist[i]+1]
                dist[better]=dist[i]+1;parent[better]=i
            result=None
            if dist[-1]<=n:
                path=[n-1]
                while path[-1]:path.append(int(parent[path[-1]]))
                result=tuple(reversed(path))
            size=(bans.bit_length()+7)//8+128+(len(result)*36 if result else 0)
            if size<=cache_limit:
                while self.path_cache and (len(self.path_cache)>=128 or self.cache_bytes+size>cache_limit):
                    _,(_,oldsize)=self.path_cache.popitem(last=False);self.cache_bytes-=oldsize
                self.path_cache[bans]=(result,size);self.cache_bytes+=size
            return result
        finally:self.shortest_seconds+=time.perf_counter()-start

    def edge_value(self,i,j,t):
        if t==self.qx[i]:return self.qy[i]
        if t==self.qx[j]:return self.qy[j]
        return (self.qy[i]*(self.qx[j]-t)+self.qy[j]*(t-self.qx[i]))/(self.qx[j]-self.qx[i])
