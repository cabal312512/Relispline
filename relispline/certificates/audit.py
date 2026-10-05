"""Whole-output rational reference, using union-root subdivision and probes.

No graph, shortcut predicate, repair predicate or production auditor is imported.
Dense external outputs have separate representation and geometric-contract labels.
"""
import math,struct,time
from fractions import Fraction as Q
from statistics import median
from .common import pairs
def sign(v):return (v>0)-(v<0)
def bits(v):return struct.pack('<d',float(v))
def interpolate(x,curve):
 xx=list(map(lambda v:Q(float(v)),curve['x']));yy=list(map(lambda v:Q(float(v)),curve['y']))
 assert len(xx)==len(yy)>=2 and all(a<b for a,b in zip(xx,xx[1:]))
 assert xx[0]==x[0] and xx[-1]==x[-1]
 # Current formats/external dense adapter all have bends at original input times.
 assert set(xx).issubset(set(x))
 vv=[];j=0
 for t in x:
  while j+1<len(xx)-1 and xx[j+1]<t:j+=1
  vv.append(yy[j]+(yy[j+1]-yy[j])*(t-xx[j])/(xx[j+1]-xx[j]))
 return vv
def profile(x,diff):
 roots=[];contacts=[];overlap=[]
 for i,(a,b) in enumerate(zip(diff,diff[1:])):
  if a*b<0:roots.append((x[i]+(x[i+1]-x[i])*a/(a-b),sign(b-a)))
  if a==b==0:overlap.append((x[i],x[i+1]))
 for i,v in enumerate(diff):
  if v==0 and (i==0 or diff[i-1]!=0) and (i==len(diff)-1 or diff[i+1]!=0):
   if 0<i<len(diff)-1 and diff[i-1]*diff[i+1]<0:roots.append((x[i],sign(diff[i+1]-diff[i-1])))
   else:contacts.append(x[i])
 return sorted(roots),contacts,overlap
def audit(d,o,metrics=True,deadline=None,skip_equal=True):
 start=time.perf_counter();n=len(d['x']);cs=o['curves'];p=len(d['series']);assert len(cs)==p
 original_repr=True;identity=True
 for y,c in zip(d['series'],cs):
  ids=c.get('indices',[])
  ok=len(ids)==len(c['x'])==len(c['y']) and len(ids)>=2 and ids[0]==0 and ids[-1]==n-1 and all(type(i) is int and 0<=i<n for i in ids) and all(a<b for a,b in zip(ids,ids[1:]))
  ok=ok and all(bits(t)==bits(d['x'][i]) and bits(v)==bits(y[i]) for i,t,v in zip(ids,c['x'],c['y']))
  original_repr &= ok;identity &= ok and len(ids)==n
 if identity and not metrics:
  return {'numeric_error_valid':True,'strict_relations_valid':True,'original_vertex_representation':True,'valid':True,'identity_bitwise':True,'seconds':time.perf_counter()-start}
 x=[Q(float(v)) for v in d['x']];ys=[[Q(float(v)) for v in y] for y in d['series']]
 values=[interpolate(x,c) for c in cs];eps=[Q(float(e)) for e in d['epsilon']]
 errors=[max(abs(a-b) for a,b in zip(y,vv)) for y,vv in zip(ys,values)]
 error_ok=all(e<=tol for e,tol in zip(errors,eps));rows=[];strict=True
 for a,b in pairs(d):
  old=[u-v for u,v in zip(ys[a],ys[b])];new=[u-v for u,v in zip(values[a],values[b])]
  mismatch=Q(0);points=0;positive_old=Q(0);positive_new=Q(0);skipped=0
  for k in range(n-1):
   if deadline is not None and k%128==0 and time.perf_counter()>deadline:raise TimeoutError('independent_audit_deadline')
   lo,hi=x[k:k+2]
   if skip_equal and old[k]==new[k] and old[k+1]==new[k+1]:
    # Exact endpoint equality identifies the entire affine difference, not a
    # floating tolerance. Its positive duration is available in closed form.
    u,v=old[k:k+2];duration=Q(0)
    if u>=0 and v>=0 and (u or v):duration=hi-lo
    elif u*v<0:
     root=lo+(hi-lo)*u/(u-v);duration=root-lo if u>0 else hi-root
    positive_old+=duration;positive_new+=duration;skipped+=1;continue
   cuts={lo,hi}
   for aa,bb in [(old[k],old[k+1]),(new[k],new[k+1])]:
    if aa*bb<0:cuts.add(lo+(hi-lo)*aa/(aa-bb))
   cuts=sorted(cuts)
   def val(u,v,t):return u+(v-u)*(t-lo)/(hi-lo)
   for t in cuts:
    if sign(val(old[k],old[k+1],t))!=sign(val(new[k],new[k+1],t)):points+=1
   for l,r in zip(cuts,cuts[1:]):
    t=(l+r)/2;s0=sign(val(old[k],old[k+1],t));s1=sign(val(new[k],new[k+1],t))
    if s0!=s1:mismatch+=r-l
    if s0>0:positive_old+=r-l
    if s1>0:positive_new+=r-l
  strict &= points==0 and mismatch==0
  ro,co,oo=profile(x,old);rn,cn,on=profile(x,new)
  matchable=len(ro)==len(rn) and [v[1] for v in ro]==[v[1] for v in rn]
  shifts=[abs(l[0]-r[0]) for l,r in zip(ro,rn)] if matchable else []
  rows.append({'pair':[a,b],'strict_violation':bool(points or mismatch),'sign_mismatch_duration':float(mismatch),
   'sign_mismatch_fraction':float(mismatch/(x[-1]-x[0])),'probe_point_violations':points,
   'equal_affine_cells_skipped':skipped,
   'old_crossings':len(ro),'new_crossings':len(rn),'crossing_count_difference':len(rn)-len(ro),
   'crossing_matching':'same count and direction sequence only' if matchable else 'unmatched: count/direction differs',
   'matched_crossings':len(shifts),'shift_max':float(max(shifts)) if shifts else None,
   'shift_median':float(median(shifts)) if shifts else None,
   'lost_contacts':len(set(co)-set(cn)),'added_contacts':len(set(cn)-set(co)),
   'overlap_changed':oo!=on,'old_overlap_duration':float(sum((r-l for l,r in oo),Q(0))),
   'new_overlap_duration':float(sum((r-l for l,r in on),Q(0))),
   'query_leading_duration_error':float(abs(positive_old-positive_new)),
   'query_first_crossing_error':float(abs(ro[0][0]-rn[0][0])) if ro and rn and matchable else None})
 return {'numeric_error_valid':error_ok,'strict_relations_valid':bool(strict),'original_vertex_representation':bool(original_repr),
  'valid':bool(error_ok and strict and original_repr),'max_errors_exact':list(map(str,errors)),
  'pairs':rows,'seconds':time.perf_counter()-start,'identity_bitwise':bool(identity)}
