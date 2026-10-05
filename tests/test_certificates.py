import itertools,random,time,json
from fractions import Fraction as Q
from unittest.mock import patch
import pytest
from relispline.certificates.common import output,full
from relispline.certificates.audit import audit
from relispline.certificates.engine import full_graph,span_superdomain,pregraph_certificates,restricted_graph,propagate,path_info

def test_complete_outputs_preserved():
    rng=random.Random(940510)
    cases=[]
    cases.append(dict(x=[0.,1.,2.,3.],series=[[-4.,-1.,1.,4.],[4.,1.,-1.,-4.]],epsilon=[2.,2.],relations='all'))
    cases.extend([
      dict(x=[0.,1.,3.,5.],series=[[0.,0.,1.,1.],[0.,0.,0.,0.]],epsilon=[1.,0.],relations='all'),
      dict(x=[0.,.125,1.,4.],series=[[-1.,0.,1.,0.],[0.,0.,0.,0.]],epsilon=[0.,1.],relations='all')])
    for _ in range(21):
      n=rng.choice([3,4,5]);p=rng.choice([2,3]);x=[0.]
      for k in range(n-1):x.append(x[-1]+rng.choice([.125,.5,2.]))
      cases.append(dict(x=x,series=[[float(rng.randrange(-4,5)) for _ in x] for _ in range(p)],epsilon=[rng.choice([0.,1.,3.]) for _ in range(p)],relations='all'))
    total=valid=0
    results=[]
    for number,d in enumerate(cases):
      deadline=time.perf_counter()+30;n=len(d['x']);p=len(d['series']);g=full_graph(d,deadline)
      u,us=span_superdomain(d,deadline);assert us['complete']
      assert all(j<=u[c][i] for c,edges in enumerate(g) for i,j in edges)
      f,cert=pregraph_certificates(d,u,deadline);assert cert['all_selected_complete']
      reduced,work=restricted_graph(d,f,deadline)
      assert all(set(es)=={(i,j) for i,j in gg if not any(i<v<j for v in ff)} for es,gg,ff in zip(reduced,g,f))
      modes={m:propagate(d,g,m,deadline) for m in ['endpoints','once','closure']}
      assert all(r[2]['fixed_point_complete'] for r in modes.values())
      ids=[(0,*[i+1 for i in range(n-2) if mask>>i&1],n-1) for mask in range(1<<(n-2))]
      lowest=None;count=0
      for selected in itertools.product(ids,repeat=p):
       total+=1;a=audit(d,output(d,selected),metrics=False)
       if not a['valid']:continue
       valid+=1;count+=1;P=sum(map(len,selected));lowest=P if lowest is None else min(lowest,P)
       for c,ii in enumerate(selected):
        assert set(f[c])<=set(ii)
        assert all(e in reduced[c] for e in zip(ii,ii[1:]))
        for es,ff,stats,paths in modes.values():
         assert all(e in es[c] for e in zip(ii,ii[1:]))
         assert set(ff[c])<=set(ii)
         assert stats['point_lower_bound']<=P
      results.append(dict(case=number,outputs=len(ids)**p,strict_outputs=count,exact_strict_minimum_points=lowest,
       forced=sum(map(len,f)),closure_bound=modes['closure'][2]['point_lower_bound']))
    d=cases[0]
    a=audit(d,output(d,[(0,3),(0,3)]))
    assert a['valid']
    for row in d['series']:
      for i,j,k in itertools.combinations(range(4),3):assert Q(row[j]-row[i])*Q(d['x'][k]-d['x'][i])!=Q(row[k]-row[i])*Q(d['x'][j]-d['x'][i])
    u,s=span_superdomain(cases[0],time.perf_counter()-1)
    assert not s['complete'] and all(v==3 for row in u for v in row)
    f,s=pregraph_certificates(cases[0],u,time.perf_counter()-1)
    assert s['roots_completed']==0 and f==[{0,3},{0,3}]

def test_completed_state_and_interruption():
    pytest.importorskip('fpzip')
    pytest.importorskip('zstandard')
    from relispline.certificates.methods import Stop,repair as old_repair
    from relispline.certificates.repair import repair
    from relispline.certificates.pipeline import run
    from relispline.certificates.graphs import full_graph,restricted_graph,state
    from relispline.certificates.engine import full_graph as original_graph,restricted_graph as original_restricted
    d=dict(x=[0.,1.,2.,3.],series=[[-4.,-1.,1.,4.],[4.,1.,-1.,-4.]],epsilon=[2.,2.],names=['A','B'],relations='all')
    identity=[tuple(range(4))]*2
    good=[(0,3)]*2
    seed=good
    mandatory=[{0,3}]*2
    rows=[]
    assert audit(d,output(d,good),metrics=False)['valid'] and audit(d,output(d,identity),metrics=False)['valid']
    def stop(stage):raise Stop('research_deadline')
    for inc,name in [(None,'none'),(identity,'identity'),(good,'audited_nonidentity')]:
      ids,rs=repair(d,seed,time.perf_counter()-1,mandatory=mandatory,restart_forced=False,incumbent=inc)
      assert ids==inc and rs['stop_stage']=='before_initialization';rows.append(dict(test='expired_before_repair',incumbent=name,passed=True))
      # One actual initial RDP completes; interruption on curve 2 must not leak it.
      from relispline.certificates import repair as cr
      real_rdp=cr.rdp;calls=[]
      def interrupted(*args,**kwargs):
       calls.append(True)
       if len(calls)==2:raise Stop('research_deadline')
       return real_rdp(*args,**kwargs)
      with patch.object(cr,'rdp',interrupted):ids,rs=repair(d,seed,time.perf_counter()+20,mandatory=mandatory,restart_forced=False,incumbent=inc)
      assert len(calls)==2 and ids==inc and rs['stop_stage']=='initialization';rows.append(dict(test='during_initialization',incumbent=name,passed=True))
      ids,rs=repair(d,seed,time.perf_counter()+20,mandatory=mandatory,restart_forced=False,incumbent=inc,stage_hook=lambda s:stop(s) if s=='conflict_repair' else None)
      assert ids==inc and rs['stop_stage']=='conflict_repair';rows.append(dict(test='during_repair_before_validation',incumbent=name,passed=True))
    old,oldstat=old_repair(d,seed,time.perf_counter()+20,mandatory=mandatory,restart_forced=False)
    new,newstat=repair(d,seed,time.perf_counter()+20,mandatory=mandatory,restart_forced=False,incumbent=identity)
    assert old==new and oldstat['iterations']==newstat['iterations']
    rows.append(dict(test='uninterrupted_same_repair',passed=True))
    gg=full_graph(d,time.perf_counter()+20,state())
    assert gg==original_graph(d,time.perf_counter()+20)
    rg,pairs=restricted_graph(d,mandatory,time.perf_counter()+20,state())
    oldrg,oldpairs=original_restricted(d,mandatory,time.perf_counter()+20)
    assert rg==oldrg and pairs==oldpairs
    rows.append(dict(test='instrumented_graphs_identical',passed=True))
    for inc,name in [(None,'none'),(identity,'identity'),(good,'audited_nonidentity')]:
      for stage,expected_graph in [('full_shape_graph',False),('after_shape_bound',True)]:
       _,r=run(d,'full_graph_none',20,incumbent=inc,core_hook=lambda s:stop(s) if s==stage else None,repair_hook=stop)
       assert r['graph_complete']==expected_graph and r['bound_valid'] and r['L']==4
       assert r['P']==(sum(map(len,inc)) if inc else None)
       assert r['candidate_audited']==(inc is not None);rows.append(dict(test=stage+'_then_repair_stop',incumbent=name,L=r['L'],P=r['P'],passed=True))
      def partial(data,deadline,progress):
       # A real first-curve complete constructor; no full graph is returned.
       first={**data,'series':data['series'][:1],'epsilon':data['epsilon'][:1]}
       full_graph(first,deadline,progress);progress['current_curve']=1
       raise Stop('research_deadline')
      with patch('relispline.certificates.pipeline.full_graph',partial):_,r=run(d,'full_graph_none',20,incumbent=inc,repair_hook=stop)
      assert not r['graph_complete'] and r['graph_progress']['curves_completed']==1 and r['L']==4 and r['bound_source']=='global_endpoints'
      assert r['P']==(sum(map(len,inc)) if inc else None);rows.append(dict(test='partial_graph_then_repair_stop',incumbent=name,passed=True))
    for edge in [dict(x=[0.,2.],series=[[0.,1.],[1.,0.]],epsilon=[0.,0.],names=['A','B'],relations='all'),{**d,'relations':[]}]:
      ids=[tuple(range(len(edge['x'])))]*2
      _,r=run(edge,'pregraph_closure',20,incumbent=ids)
      assert r['bound_valid'] and r['candidate_audited'] and r['certificate']['coverage']==1
      rows.append(dict(test='n2' if len(edge['x'])==2 else 'empty_R',L=r['L'],P=r['P'],passed=True))

def test_independent_witness_rejects_changed_claim():
    from relispline.certificates import certify_vertices
    from relispline.certificates.witness import verify_witness
    from relispline.certificates.api import _data
    from copy import deepcopy
    d=_data([0,1,2,3],{'A':[-3,-2,1,2],'B':[2,1,-2,-3]},0)
    result=certify_vertices(d['x'],d['series'],epsilon=d['epsilon'],core_budget=5)
    checked=verify_witness(d,result['upper_spans'],result['certificate'])
    assert checked['valid'] and checked['forced_indices']==result['forced_indices']
    damaged=deepcopy(result['certificate'])
    assert damaged['proofs']
    damaged['proofs'][0]['root']='0'
    with pytest.raises(AssertionError):verify_witness(d,result['upper_spans'],damaged)

@pytest.mark.parametrize('method',['full_graph_none','full_graph_endpoints','pregraph_closure'])
def test_file_bounds_and_actual_delivery(method):
    pytest.importorskip('fpzip')
    pytest.importorskip('zstandard')
    from relispline.certificates import compress_certified,decode_certified
    from relispline.certificates.api import _data
    d=_data([0,1,2,3],{'A':[-4,-1,1,4],'B':[4,1,-1,-4]},2)
    blob,report=compress_certified(d['x'],d['series'],epsilon=d['epsilon'],method=method,core_budget=5)
    assert report['delivered_bytes']<=report['baseline_bytes']
    assert report['candidate']['L']<=report['candidate']['P']
    assert audit(d,decode_certified(blob),metrics=False)['valid']
    assert not report['compressed_file_optimal']

@pytest.mark.parametrize('bad',[True,-1,float('inf'),float('nan'),'1'])
def test_invalid_budget(bad):
    from relispline.certificates import certify_vertices
    with pytest.raises(ValueError):certify_vertices([0,1],[[0,1],[1,0]],epsilon=0,core_budget=bad)
