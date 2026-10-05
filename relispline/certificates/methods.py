"""Error-only baselines, monotone relation repair, and exact event certificates."""
import bisect,time
import numpy as np
from fractions import Fraction as Q
from .common import output,pairs
from relispline.many_graph import ShapeGraph
from relispline.many_graph import ResourceLimit
from relispline.sweep import _Deadline
from relispline.byte_search import WeightedPaths

class Stop(TimeoutError):pass
def check(deadline):
 if deadline is not None and time.perf_counter()>=deadline:raise Stop('research_deadline')
def sgn(v):return (v>0)-(v<0)
def safe_chord(x,y,lo,hi,e):
 if hi-lo<=1:return True
 xx=np.asarray(x[lo:hi+1]);yy=np.asarray(y[lo:hi+1]);dt=float(xx[-1])-float(xx[0])
 if np.all(yy==yy[0]):return True
 def enclosure(v):return np.nextafter(v,-np.inf),np.nextafter(v,np.inf)
 def multiply(a,b):
  terms=[a[i]*b[j] for i in (0,1) for j in (0,1)]
  return np.nextafter(np.minimum.reduce(terms),-np.inf),np.nextafter(np.maximum.reduce(terms),np.inf)
 # Outward-rounded cross products bound the rational chord error under IEEE
 # binary64 arithmetic, including underflow. Uncertain/overflow cases use Q.
 with np.errstate(over='ignore',invalid='ignore',under='ignore',divide='ignore'):
  DX=enclosure(np.float64(xx[-1])-np.float64(xx[0]));DY=enclosure(np.float64(yy[-1])-np.float64(yy[0]))
  A=multiply(enclosure(yy-np.float64(yy[0])),DX)
  B=multiply(DY,enclosure(xx-np.float64(xx[0])))
  res=(np.nextafter(A[0]-B[1],-np.inf),np.nextafter(A[1]-B[0],np.inf))
  upper=np.maximum(np.abs(res[0]),np.abs(res[1]));lower=multiply((np.float64(e),np.float64(e)),DX)[0]
 if DX[0]>0 and np.all(np.isfinite(upper)) and np.all(upper<=lower):return True
 # Borderlines use exact arithmetic; no allclose or epsilon widening.
 qx=list(map(lambda v:Q(float(v)),xx));qy=list(map(lambda v:Q(float(v)),yy));tol=Q(float(e))
 return all(abs(a-(qy[0]+(qy[-1]-qy[0])*(t-qx[0])/(qx[-1]-qx[0])))<=tol for t,a in zip(qx,qy))
def rdp(x,y,e,mandatory=(),deadline=None):
 required=sorted(set([0,len(x)-1,*mandatory]));retained=set(required)
 todo=list(zip(required,required[1:]))
 while todo:
  check(deadline);lo,hi=todo.pop()
  if safe_chord(x,y,lo,hi,e):continue
  xx=np.asarray(x[lo:hi+1]);yy=np.asarray(y[lo:hi+1])
  with np.errstate(over='ignore',invalid='ignore'):
   err=np.abs(yy-(yy[0]+(yy[-1]-yy[0])*(xx-xx[0])/(xx[-1]-xx[0])))
  mid=lo+int(np.argmax(err[1:-1]))+1
  retained.add(mid);todo.extend([(lo,mid),(mid,hi)])
 return tuple(sorted(retained))
def graphs(d,deadline):
 result=[];p=len(d['series'])
 for y,e in zip(d['series'],d['epsilon']):
  check(deadline);result.append(ShapeGraph(np.asarray(d['x']),np.asarray(y),e,'filtered',deadline,128*1024**2//p))
 return result
def shape_only(d,deadline,exact_cutoff=512):
 start=time.perf_counter();gg=None;reason='scalable_vertical_RDP';optimal=False
 if len(d['x'])<=exact_cutoff:
  try:
   gg=graphs(d,deadline);ids=[g.shortest(deadline=deadline) for g in gg]
   if all(ids):return ids,gg,{'seconds':time.perf_counter()-start,'point_optimal_without_relations':True,'reason':'complete_shape_DAG'}
  except (TimeoutError,_Deadline,ResourceLimit):reason='graph_incomplete_then_RDP';gg=None
 try:ids=[rdp(d['x'],y,e,deadline=deadline) for y,e in zip(d['series'],d['epsilon'])]
 except TimeoutError:ids=[tuple(range(len(d['x']))) for _ in d['series']];reason+=';identity_fallback'
 return ids,gg,{'seconds':time.perf_counter()-start,'point_optimal_without_relations':optimal,'reason':reason}
def sampled_values(d,ids):
 x=[Q(float(t)) for t in d['x']];vv=[]
 for y,ii in zip(d['series'],ids):
  q=[Q(float(t)) for t in y];values=[];seg=0
  for k,t in enumerate(x):
   while seg+1<len(ii)-1 and ii[seg+1]<k:seg+=1
   i,j=ii[seg:seg+2];values.append(q[k] if k in (i,j) else q[i]+(q[j]-q[i])*(t-x[i])/(x[j]-x[i]))
  vv.append(values)
 return vv
def conflict_cells(d,ids,deadline=None):
 vv=sampled_values(d,ids);bad=[];ys=[[Q(float(v)) for v in y] for y in d['series']]
 for a,b in pairs(d):
  for k in range(len(d['x'])-1):
   if k%128==0:check(deadline)
   u=ys[a][k]-ys[b][k];v=ys[a][k+1]-ys[b][k+1];r=vv[a][k]-vv[b][k];s=vv[a][k+1]-vv[b][k+1]
   if sgn(u)!=sgn(r) or sgn(v)!=sgn(s) or (u*v<0 and u*(s-r)!=r*(v-u)):
    bad.append((a,b,k))
 return bad
def repair(d,initial,deadline,gg=None,rule='cell',mandatory=None,restart_forced=True):
 """Never remove a previously retained vertex. Restore/re-simplify split segments.

Every new chord is shape-tested; replacing a whole old edge by original samples
is the guaranteed fallback. Revisiting all protected pairs handles new conflicts.
"""
 start=time.perf_counter();ids=[tuple(v) for v in initial];iterations=0;changed=0
 required=[set(ii) for ii in ids]
 if mandatory:
  # The error-only seed is not a valid strict incumbent. Necessary endpoints can
  # replace its arbitrary tie choices before the monotone repair process starts.
  if restart_forced:required=[{0,len(d['x'])-1,*m} for m in mandatory]
  for r,m in zip(required,mandatory):r.update(m)
 weighted=WeightedPaths(gg,deadline) if gg else None
 if mandatory:
  ids=[weighted.shortest(c,[1]*len(d['x']),on=sum(1<<i for i in r))[1] if weighted else rdp(d['x'],d['series'][c],d['epsilon'][c],r,deadline) for c,r in enumerate(required)]
 try:
  while True:
   bad=conflict_cells(d,ids,deadline)
   if not bad:break
   old=sum(map(len,ids));iterations+=1
   for a,b,k in bad:
    for c in (a,b):
     if rule=='full':
      seg=min(bisect.bisect_right(ids[c],k)-1,len(ids[c])-2);lo,hi=ids[c][seg:seg+2]
      required[c].update(range(lo,hi+1))
     else:required[c].update((k,k+1))
   for c,r in enumerate(required):
    check(deadline)
    if weighted:
     answer=weighted.shortest(c,[1]*len(d['x']),on=sum(1<<i for i in r))
     ids[c]=answer[1] if answer else tuple(range(len(d['x'])))
    else:ids[c]=rdp(d['x'],d['series'][c],d['epsilon'][c],r,deadline)
    required[c].update(ids[c])
   assert sum(map(len,ids))>old,'Conflict repair must make monotone progress'
   changed+=sum(map(len,ids))-old
 except (TimeoutError,_Deadline,ResourceLimit):
  ids=[tuple(range(len(d['x']))) for _ in d['series']]
  return ids,{'seconds':time.perf_counter()-start,'iterations':iterations,'inserted':changed,'reason':'deadline_identity_fallback','optimal':False}
 return ids,{'seconds':time.perf_counter()-start,'iterations':iterations,'inserted':changed,'reason':'repair_complete','optimal':False}

def event_certificates(d,gg,deadline=None,version='scan',max_roots=None):
 """Complete chord-domain equality join, never a radius/window candidate filter.

For each interior original crossing, possible chord values from both curves must
intersect. Intersecting endpoints of every compatible chord gives necessary vertices.
Partial processing is safe only after each individual root's complete join finishes.
"""
 if len(gg)!=len(d['series']) or any(len(g.rows)!=len(d['x']) or not hasattr(g,'edge_count') for g in gg):
  raise ValueError('Necessary-point inference requires complete constructed shape graphs')
 if version not in ('scan','sweep'):raise ValueError(version)
 start=time.perf_counter();p=len(gg);forced=[{0,len(d['x'])-1} for _ in gg];events=[];proofs=[];edge_values=0
 for a,b in pairs(d):
  for k in range(len(d['x'])-1):
   u=gg[a].qy[k]-gg[b].qy[k];v=gg[a].qy[k+1]-gg[b].qy[k+1]
   if u*v<0:events.append((k,a,b,gg[a].qx[k]+(gg[a].qx[k+1]-gg[a].qx[k])*u/(u-v)))
 events.sort();active=[{} for _ in gg];nextrow=[0]*p;processed=0
 def edges(c,k):
  if version=='scan':return [(i,int(j)) for i,row in enumerate(gg[c].rows) for j in row if i<=k<int(j)]
  while nextrow[c]<=k:
   i=nextrow[c]
   for j in gg[c].rows[i]:active[c][(i,int(j))]=int(j)
   nextrow[c]+=1
  for edge,j in list(active[c].items()):
   if j<=k:del active[c][edge]
  return list(active[c])
 try:
  for k,a,b,t in events:
   check(deadline)
   if max_roots is not None and processed>=max_roots:break
   maps=[]
   for c in (a,b):
    m={}
    for edge in edges(c,k):
     check(deadline);v=gg[c].edge_value(*edge,t);m.setdefault(v,[]).append(edge);edge_values+=1
    maps.append(m)
   values=maps[0].keys()&maps[1].keys();assert values,'Original cell edges must remain compatible'
   additions=[]
   for c,m in zip((a,b),maps):
    compatible=[edge for v in values for edge in m[v]];required=set(compatible[0])
    for edge in compatible[1:]:required.intersection_update(edge)
    forced[c].update(required);additions.append(sorted(required))
   proofs.append({'pair':[a,b],'cell':k,'root_exact':str(t),'shared_root_values':len(values),
    'compatible_edges':[sum(len(m[v]) for v in values) for m in maps],'necessary_endpoints':additions})
   processed+=1
 except TimeoutError:pass
 return forced,{'seconds':time.perf_counter()-start,'roots_total':len(events),'roots_completed':processed,
  'all_roots_completed':processed==len(events),'edge_values':edge_values,'version':version,
  'forced_per_curve':list(map(len,forced)),'forced_union':len(set().union(*forced)),
  'point_lower_bound_from_completed_root_joins':sum(map(len,forced)),
  'bound_scope':'All strict original-vertex outputs; vertex count only; no entropy/compressed-file bound',
  'certificate':'necessary original vertices only; complete graphs, complete per-root chord joins',
  'proof_records':proofs}
