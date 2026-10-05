"""Same repair algorithm, with its initialisation inside the stop handler."""
import bisect,time
from .methods import rdp,conflict_cells,check
from relispline.byte_search import WeightedPaths
from relispline.many_graph import ResourceLimit
from relispline.sweep import _Deadline

def repair(d,initial,deadline,gg=None,rule='cell',mandatory=None,restart_forced=True,incumbent=None,stage_hook=None):
 """incumbent must already have passed the separate complete-output auditor.

 No extra seed, constraint, precision or repair time is introduced. Without an
 audited incumbent, interruption returns None; partial RDP/repair is never valid.
 """
 start=time.perf_counter();ids=[tuple(v) for v in initial];iterations=0;changed=0;stage='before_initialization'
 required=[set(ii) for ii in ids]
 try:
  if stage_hook:stage_hook(stage)
  check(deadline)
  if mandatory:
   if restart_forced:required=[{0,len(d['x'])-1,*m} for m in mandatory]
   for r,m in zip(required,mandatory):r.update(m)
  weighted=WeightedPaths(gg,deadline) if gg else None
  stage='initialization'
  if stage_hook:stage_hook(stage)
  if mandatory:
   ids=[weighted.shortest(c,[1]*len(d['x']),on=sum(1<<i for i in r))[1] if weighted else rdp(d['x'],d['series'][c],d['epsilon'][c],r,deadline) for c,r in enumerate(required)]
  stage='conflict_repair'
  if stage_hook:stage_hook(stage)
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
 except (TimeoutError,_Deadline,ResourceLimit) as exc:
  answer=None if incumbent is None else [tuple(v) for v in incumbent]
  return answer,dict(seconds=time.perf_counter()-start,iterations=iterations,inserted=changed,
   reason='interrupted_preserve_audited_incumbent' if answer else 'interrupted_no_audited_incumbent',
   stop_stage=stage,stop_deadline='repair',stop_exception=repr(exc),search_complete=False,incumbent_retained=answer is not None,optimal=False)
 return ids,dict(seconds=time.perf_counter()-start,iterations=iterations,inserted=changed,reason='repair_complete',
  stop_stage=None,stop_deadline=None,search_complete=True,incumbent_retained=False,optimal=False)
