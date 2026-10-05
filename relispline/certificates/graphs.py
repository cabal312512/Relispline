"""Same graph construction with completed-boundary diagnostic counters."""
import time
import numpy as np
from .engine import ConstantGraph
from .methods import check
from relispline.many_graph import ShapeGraph

def _complete(g,state):
 state['completed_shape_constructors']+=1
 state['completed_shape_array_edges']+=g.edge_count
 for name,val in g.stats.items():
  if isinstance(val,(int,float)) and not isinstance(val,bool):state['completed_constructor_stats'][name]=state['completed_constructor_stats'].get(name,0)+val

def state():return dict(curves_started=0,curves_completed=0,completed_shape_constructors=0,completed_shape_array_edges=0,
 current_curve=None,current_gap=None,completed_constructor_stats={},partial_constructor_counters='unavailable: constructor did not return')

def full_graph(d,deadline,progress):
 result=[]
 for c,(y,e) in enumerate(zip(d['series'],d['epsilon'])):
  progress.update(current_curve=c,current_gap=None);progress['curves_started']+=1
  check(deadline);g=ShapeGraph(np.asarray(d['x']),np.asarray(y),e,'filtered',deadline,128*1024**2//len(d['series']))
  _complete(g,progress);result.append({(i,int(j)) for i,row in enumerate(g.rows) for j in row});progress['curves_completed']+=1
 progress.update(current_curve=None,current_gap=None)
 return result

def restricted_graph(d,forced,deadline,progress,implicit_constants=True):
 result=[];checked_pairs=0
 for c,(y,e,f) in enumerate(zip(d['series'],d['epsilon'],forced)):
  progress.update(current_curve=c);progress['curves_started']+=1
  if implicit_constants and all(v==y[0] for v in y):
   result.append(ConstantGraph(len(y),f));progress['curves_completed']+=1;continue
  edges=set();ff=sorted(f)
  for lo,hi in zip(ff,ff[1:]):
   progress['current_gap']=[lo,hi];check(deadline);delta=hi-lo;checked_pairs+=delta*(delta+1)//2
   if delta==1:edges.add((lo,hi));continue
   g=ShapeGraph(np.asarray(d['x'][lo:hi+1]),np.asarray(y[lo:hi+1]),e,'filtered',deadline,128*1024**2//len(d['series']))
   _complete(g,progress);edges.update((lo+i,lo+int(j)) for i,row in enumerate(g.rows) for j in row)
  result.append(edges);progress['curves_completed']+=1
 progress.update(current_curve=None,current_gap=None)
 return result,checked_pairs
