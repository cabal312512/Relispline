"""Exact necessary relaxations. No global-byte optimality claims."""
import time,bisect
from fractions import Fraction as Q
from types import SimpleNamespace
import numpy as np
from .common import pairs
from relispline.many_graph import ShapeGraph
from .methods import check

class ConstantGraph:
 """Implicit complete DAG within mandatory gaps, including every path."""
 def __init__(self,n,forced):self.n=n;self.forced=tuple(sorted(forced))
 def __len__(self):return sum((b-a)*(b-a+1)//2 for a,b in zip(self.forced,self.forced[1:]))
 def __contains__(self,edge):
  i,j=edge;return 0<=i<j<self.n and bisect.bisect_right(self.forced,i)==bisect.bisect_left(self.forced,j)
 def __iter__(self):
  for a,b in zip(self.forced,self.forced[1:]):
   for i in range(a,b):
    for j in range(i+1,b+1):yield i,j
 def endpoints_at(self,k):
  lo=self.forced[bisect.bisect_right(self.forced,k)-1];hi=self.forced[bisect.bisect_right(self.forced,k)]
  return ({lo} if lo==k else set())|({hi} if hi==k+1 else set())

class ValueEvaluator:
 def __init__(self,x,ys,version):self.x=x;self.ys=ys;self.version=version;self.cache={};self.hits=0
 def __call__(self,c,e,t):
  if self.version=='direct':return value(self.x,self.ys[c],e,t)
  i,j=e;y=self.ys[c]
  if y[i]==y[j]:return y[i]
  key=c,i,j
  if key in self.cache:self.hits+=1;m,b=self.cache[key]
  else:
   m=(y[j]-y[i])/(self.x[j]-self.x[i]);b=y[i]-m*self.x[i]
   if len(self.cache)>=65536:self.cache.clear()
   self.cache[key]=m,b
  return m*t+b

def rational(d):return [Q(float(x)) for x in d['x']],[[Q(float(y)) for y in row] for row in d['series']]
def roots(d,x=None,ys=None):
 if x is None:x,ys=rational(d)
 events=[]
 for a,b in pairs(d):
  for k in range(len(x)-1):
   u=ys[a][k]-ys[b][k];v=ys[a][k+1]-ys[b][k+1]
   if u*v<0:events.append((k,a,b,x[k]+(x[k+1]-x[k])*u/(u-v)))
 return sorted(events)
def value(x,y,e,t):
 i,j=e;return (y[i]*(x[j]-t)+y[j]*(t-x[i]))/(x[j]-x[i])
def full_graph(d,deadline):
 result=[]
 for y,e in zip(d['series'],d['epsilon']):
  check(deadline);g=ShapeGraph(np.asarray(d['x']),np.asarray(y),e,'filtered',deadline,128*1024**2//len(d['series']))
  result.append({(i,int(j)) for i,row in enumerate(g.rows) for j in row})
 return result
def restricted_graph(d,forced,deadline,implicit_constants=True):
 """Every shape edge not skipping a proved mandatory vertex, exactly."""
 result=[];checked_pairs=0
 for y,e,f in zip(d['series'],d['epsilon'],forced):
  if implicit_constants and all(v==y[0] for v in y):result.append(ConstantGraph(len(y),f));continue
  edges=set();ff=sorted(f)
  for lo,hi in zip(ff,ff[1:]):
   check(deadline);delta=hi-lo;checked_pairs+=delta*(delta+1)//2
   if delta==1:edges.add((lo,hi));continue
   g=ShapeGraph(np.asarray(d['x'][lo:hi+1]),np.asarray(y[lo:hi+1]),e,'filtered',deadline,128*1024**2//len(d['series']))
   edges.update((lo+i,lo+int(j)) for i,row in enumerate(g.rows) for j in row)
  result.append(edges)
 return result,checked_pairs
def path_info(edges,n):
 if isinstance(edges,ConstantGraph):return edges,set(edges.forced),len(edges.forced),edges.forced
 rows=[[] for _ in range(n)]
 for i,j in edges:rows[i].append(j)
 forward=[0]*n;forward[0]=1;dist=[n+1]*n;dist[0]=1;parent=[-1]*n
 for i,ends in enumerate(rows):
  for j in sorted(ends):
   forward[j]+=forward[i]
   if dist[i]+1<dist[j]:dist[j]=dist[i]+1;parent[j]=i
 backward=[0]*n;backward[-1]=1
 for i in range(n-2,-1,-1):backward[i]=sum(backward[j] for j in rows[i])
 assert forward[-1], 'Identity path must survive every safe relaxation'
 reachable={(i,j) for i,j in edges if forward[i] and backward[j]}
 necessary={i for i in range(n) if forward[i]*backward[i]==forward[-1]}
 path=[n-1]
 while path[-1]:path.append(parent[path[-1]])
 return reachable,necessary,dist[-1],tuple(reversed(path))
def root_maps(edges,events,x,ys,deadline,version='affine'):
 prepared=[];active=[{} for _ in edges];rows=[{} for _ in edges];cursor=[0]*len(edges)
 evaluate=ValueEvaluator(x,ys,version)
 for c,es in enumerate(edges):
  if isinstance(es,ConstantGraph):continue
  for i,j in es:rows[c].setdefault(i,[]).append(j)
 for k,a,b,t in events:
  check(deadline);maps=[]
  for c in (a,b):
   if isinstance(edges[c],ConstantGraph):maps.append({ys[c][0]:None});continue
   while cursor[c]<=k:
    i=cursor[c];active[c].update({(i,j):j for j in rows[c].get(i,[])});cursor[c]+=1
   for edge,j in list(active[c].items()):
    if j<=k:del active[c][edge]
   m={}
   for e in active[c]:m.setdefault(evaluate(c,e,t),set()).add(e)
   maps.append(m)
  prepared.append((k,a,b,t,maps))
 return prepared
def propagate(d,graph,mode,deadline,events=None,version='affine'):
 """Completed removals remain safe on deadline; report fixed-point separately."""
 start=time.perf_counter();x,ys=rational(d);events=roots(d,x,ys) if events is None else events
 es=[v if isinstance(v,ConstantGraph) else set(v) for v in graph];n=len(x);initial=sum(map(len,es));forced=[set(v.forced) if isinstance(v,ConstantGraph) else {0,n-1} for v in es];passes=0;complete=False;processed=0
 try:
  maps=root_maps(es,events,x,ys,deadline,version)
  while True:
   check(deadline);changed=False;passes+=1
   for k,a,b,t,mm in maps:
    check(deadline);live=[]
    for c,m in zip((a,b),mm):
     live.append(m if isinstance(es[c],ConstantGraph) else {v:ee & es[c] for v,ee in m.items() if ee & es[c]})
    common=set(live[0])&set(live[1]);assert common
    for c,m in zip((a,b),live):
     if isinstance(es[c],ConstantGraph):
      assert ys[c][0] in common;forced[c].update(es[c].endpoints_at(k));continue
     candidates=set().union(*(ee for v,ee in m.items() if v in common))
     intersection=set(next(iter(candidates)))
     for e in candidates:intersection.intersection_update(e)
     forced[c].update(intersection)
     if mode!='endpoints':
      rejected=set().union(*(ee for v,ee in m.items() if v not in common)) if any(v not in common for v in m) else set()
      if rejected:es[c].difference_update(rejected);changed=True
    processed+=1
   if mode=='closure':
    for c in range(len(es)):
     reachable,mandatory,lower,path=path_info(es[c],n)
     if reachable!=es[c]:es[c]=reachable;changed=True
     forced[c].update(mandatory)
   if mode in ('endpoints','once') or not changed:complete=True;break
 except TimeoutError:pass
 # Necessary endpoints can also safely rule out every edge that skips them.
 forced_removed=0
 for c,ff in enumerate(forced):
  if isinstance(es[c],ConstantGraph):es[c]=ConstantGraph(n,ff);continue
  ordered=sorted(ff);old=len(es[c])
  es[c]={(i,j) for i,j in es[c] if bisect.bisect_right(ordered,i)==bisect.bisect_left(ordered,j)}
  forced_removed+=old-len(es[c])
 infos=[path_info(e,n) for e in es]
 if mode=='closure':
  for f,info in zip(forced,infos):f.update(info[1])
 return es,forced,dict(mode=mode,initial_edges=initial,remaining_edges=sum(map(len,es)),removed_edges=initial-sum(map(len,es)),
  passes=passes,root_visits_completed=processed,roots_total=len(events),fixed_point_complete=complete,forced_skip_edges_removed=forced_removed,
  point_lower_bound=sum(info[2] for info in infos),forced_points=sum(map(len,forced)),seconds=time.perf_counter()-start),[info[3] for info in infos]

def span_superdomain(d,deadline,version='runs'):
 """No shape graph. All shape edges lie in (i,j) with i<j<=U[i]."""
 start=time.perf_counter();x,ys=rational(d);n=len(x);upper=[[n-1]*n for _ in ys];steps=rows=0;complete=False;skipped=0
 try:
  for c,(y,e) in enumerate(zip(ys,d['epsilon'])):
   tol=Q(float(e))
   runend=list(range(n));end=n-1
   for k in range(n-1,-1,-1):
    if k==n-1 or y[k]!=y[k+1]:end=k
    runend[k]=end
   for i in range(n-1):
    check(deadline);lo=hi=None
    j=i+1
    while j<n:
     if steps%128==0:check(deadline)
     steps+=1;dx=x[j]-x[i];l=(y[j]-y[i]-tol)/dx;u=(y[j]-y[i]+tol)/dx
     lo=l if lo is None else max(lo,l);hi=u if hi is None else min(hi,u)
     if lo>hi:upper[c][i]=j;break
     last=runend[j] if version=='runs' else j
     if last>j:
      # Within an equal-height run each bound is monotone in positive dx;
      # first and last constraints suffice. Find first empty prefix if needed.
      def bounds_at(k):
       dx=x[k]-x[i];return max(lo,(y[k]-y[i]-tol)/dx),min(hi,(y[k]-y[i]+tol)/dx)
      ll,hh=bounds_at(last);steps+=1
      if ll>hh:
       left,right=j+1,last
       while left<right:
        mid=(left+right)//2;ml,mh=bounds_at(mid);steps+=1
        if ml>mh:right=mid
        else:left=mid+1
       upper[c][i]=left;break
      lo,hi=ll,hh;skipped+=last-j;j=last
     j+=1
    rows+=1
  complete=True
 except TimeoutError:pass
 return upper,dict(complete=complete,completed_rows=rows,anchor_constraint_steps=steps,constant_run_constraints_skipped=skipped,version=version,
  candidate_superedges=sum(max(0,j-i) for up in upper for i,j in enumerate(up)),seconds=time.perf_counter()-start)
def pregraph_certificates(d,upper,deadline,max_roots=0,version='affine'):
 start=time.perf_counter();x,ys=rational(d);events=roots(d,x,ys);total=len(events)
 if max_roots and len(events)>max_roots:events=[events[(i*len(events))//max_roots] for i in range(max_roots)]
 n=len(x);forced=[{0,n-1} for _ in ys];active=[{} for _ in ys];cursor=[0]*len(ys);proof=[];values=0;evaluate=ValueEvaluator(x,ys,version)
 constant=[all(v==y[0] for v in y) for y in ys]
 try:
  for k,a,b,t in events:
   check(deadline);maps=[]
   for c in (a,b):
    if constant[c]:maps.append({ys[c][0]:None});continue
    while cursor[c]<=k:
     i=cursor[c];active[c][i]=upper[c][i];cursor[c]+=1
    for i,j in list(active[c].items()):
     if j<=k:del active[c][i]
    m={}
    for i,u in active[c].items():
     for j in range(k+1,u+1):
      if values%128==0:check(deadline)
      values+=1;m.setdefault(evaluate(c,(i,j),t),[]).append((i,j))
    maps.append(m)
   common=set(maps[0])&set(maps[1]);assert common;additions=[];counts=[]
   for c,m in zip((a,b),maps):
    if constant[c]:
     assert ys[c][0] in common;additions.append(sorted(ConstantGraph(n,{0,n-1}).endpoints_at(k)));counts.append((k+1)*(n-k-1));continue
    compatible=[e for v in common for e in m[v]];intersection=set(compatible[0]);counts.append(len(compatible))
    for edge in compatible[1:]:intersection.intersection_update(edge)
    additions.append(sorted(intersection))
   # Commit both curves only after the whole conservative domain is complete.
   for c,ff in zip((a,b),additions):forced[c].update(ff)
   proof.append(dict(cell=k,pair=[a,b],root=str(t),superdomain_sizes=[(k+1)*(n-k-1) if constant[c] else sum(map(len,m.values())) for c,m in zip((a,b),maps)],compatible_chords=counts,necessary_endpoints=additions))
 except TimeoutError:pass
 gaps=[j-i for f in forced for i,j in zip(sorted(f),sorted(f)[1:])]
 return forced,dict(roots_total=total,roots_selected=len(events),roots_completed=len(proof),
  coverage=len(proof)/total if total else 1,all_selected_complete=len(proof)==len(events),
  forced_points=sum(map(len,forced)),candidate_values_evaluated=values,affine_cache_hits=evaluate.hits,version=version,gap_max=max(gaps),gap_sum_squares=sum(g*g for g in gaps),
  gap_quantiles=np.quantile(gaps,[0,.5,.9,.99,1]).tolist(),seconds=time.perf_counter()-start,proofs=proof)
