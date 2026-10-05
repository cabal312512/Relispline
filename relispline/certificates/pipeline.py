"""Frozen-r1 interruption/state fix; same numerical engine and repair sequence."""
import time
from .common import output
from .engine import path_info,propagate,span_superdomain,pregraph_certificates,ConstantGraph
from .graphs import full_graph,restricted_graph,state as graph_progress
from .methods import Stop
from relispline.many_graph import ResourceLimit
from relispline.sweep import _Deadline
from .repair import repair
from .audit import audit
from .formats import fair_formats

def run(d,method,budget,incumbent=None,checkpoint=None,repair_hook=None,core_hook=None):
 start=time.perf_counter();n=len(d['x']);p=len(d['series']);deadline=start+budget
 f=[{0,n-1} for _ in d['series']];lower=2*p;graph=None;span=cert=prop=None
 graph_complete=False;graph_attempted=False;core_exception=None;stage='core_start';pairs_generated=None;graph_start=None;graph_end=None
 bound_source='global_endpoints';paths=[tuple(sorted(v)) for v in f];progress=graph_progress()
 def hook(name):
  if core_hook:core_hook(name)
 try:
  if method=='pregraph_closure':
   stage='span_domains';hook(stage);u,span=span_superdomain(d,start+budget*.35)
   stage='pregraph_roots';hook(stage);f,cert=pregraph_certificates(d,u,start+budget*.7);cert['upper_spans']=u
   lower=sum(map(len,f));bound_source='completed_root_necessary_points'
   stage='reduced_shape_graph';graph_attempted=True;graph_start=time.perf_counter();hook(stage)
   graph,pairs_generated=restricted_graph(d,f,deadline,progress);graph_end=time.perf_counter();graph_complete=True
  elif method in ('full_graph_none','full_graph_endpoints'):
   stage='full_shape_graph';graph_attempted=True;graph_start=time.perf_counter();hook(stage)
   graph=full_graph(d,deadline,progress);graph_end=time.perf_counter();graph_complete=True
  else:raise ValueError(method)
  stage='shape_shortest_paths';hook(stage);infos=[path_info(e,n) for e in graph];paths=[v[3] for v in infos]
  lower=sum(v[2] for v in infos);bound_source='complete_shape_graph_shortest_paths'
  stage='after_shape_bound';hook(stage)
  if method=='full_graph_endpoints' or (method=='pregraph_closure' and time.perf_counter()<deadline):
   stage='support_propagation';hook(stage)
   graph,f,prop,paths=propagate(d,graph,'endpoints' if method=='full_graph_endpoints' else 'closure',deadline)
   lower=prop['point_lower_bound'];bound_source='safe_support_path_relaxation'
 except (TimeoutError,ResourceLimit,_Deadline) as exc:
  # State already assigned at completed boundaries survives. A failed graph
  # function exposes no safe partial graph, so it cannot supply a graph bound.
  core_exception=repr(exc);paths=[tuple(sorted(v)) for v in f];lower=max(lower,sum(map(len,f)))
 core_done=time.perf_counter()
 details=dict(method=method,core_budget_seconds=budget,core_seconds=core_done-start,core_completed=core_exception is None,
  core_stop_stage=None if core_exception is None else stage,core_stop_exception=core_exception,
  core_deadline='core' if core_exception and ('Deadline' in core_exception or 'deadline' in core_exception.lower()) else None,
  graph_complete=graph_complete,graph_attempted=graph_attempted,graph_state='complete' if graph_complete else ('partial_curves_not_usable' if progress['curves_completed'] else ('incomplete_not_returned' if graph_attempted else 'not_attempted')),
  graph_progress=progress,
  graph_seconds=(graph_end or core_done)-graph_start if graph_start is not None else None,
  graph_edges=None if graph is None else sum(map(len,graph)),implicit_constant_edges=None if graph is None else sum(len(g) for g in graph if isinstance(g,ConstantGraph)),
  candidate_pairs_generated=pairs_generated,span=span,certificate=cert,propagation=prop,
  certificate_complete=bool(cert and cert['coverage']==1) if cert is not None else (bool(prop and prop['fixed_point_complete']) if method=='full_graph_endpoints' else None),
  propagation_complete=None if prop is None else prop['fixed_point_complete'],
  F=sum(map(len,f)),forced_indices=[sorted(v) for v in f],L=lower,bound_valid=True,bound_source=bound_source,
  audited_incumbent_available=incumbent is not None,audited_nonidentity_incumbent_available=incumbent is not None and sum(map(len,incumbent))<n*p,
  scope='Same numerical engine and 15s repair; interruption handling/state preservation only. No byte-optimum claim.')
 if checkpoint:checkpoint('core',details)
 repair_start=time.perf_counter()
 ids,rs=repair(d,paths,repair_start+15,gg=None,mandatory=f,restart_forced=False,incumbent=incumbent,stage_hook=repair_hook)
 details.update(repair_budget_seconds=15,repair=rs,repair_search_complete=rs['search_complete'],repair_deadline_expired=rs['stop_stage'] is not None)
 if ids is None:
  details.update(candidate_audited=False,candidate_available=False,P=None,point_optimal_certified=False,selector_total_seconds=time.perf_counter()-start)
  if checkpoint:checkpoint('repair_no_incumbent',details)
  return None,details
 details['output_indices']=[list(v) for v in ids]
 # Audit and encoding are still separately paid, on unchanged coordinates.
 audit_start=time.perf_counter();checked=audit(d,output(d,ids),metrics=False,deadline=time.perf_counter()+90)
 details.update(candidate_audited=checked['valid'],candidate_audit_seconds=time.perf_counter()-audit_start)
 if not checked['valid']:
  details.update(candidate_available=False,P=None,point_optimal_certified=False,selector_total_seconds=time.perf_counter()-start)
  if checkpoint:checkpoint('candidate_invalid',details)
  return None,details
 P=sum(map(len,ids));assert lower<=P
 details.update(P=P,gap_upper=(P-lower)/P,relative_excess_upper=(P-lower)/lower if lower>0 else None,
  point_optimal_certified=lower==P,candidate_available=True,candidate_is_identity=P==n*p,candidate_is_audited_nonidentity=P<n*p,valid=True)
 if checkpoint:checkpoint('audited_candidate',details)
 candidate,enc,encinfo=fair_formats(d,output(d,ids));assert candidate[3]['valid'];done=time.perf_counter()
 details.update(candidate_and_source_audit_seconds=done-core_done-rs['seconds'],selector_total_seconds=done-start,
  candidate_bytes=len(candidate[0]),candidate_selected=candidate[1],codec_formats=enc,codec_measurement=encinfo)
 if checkpoint:checkpoint('encoded_candidate',details)
 return candidate,details
