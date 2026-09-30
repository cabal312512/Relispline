import json
import math
from fractions import Fraction as F
import pytest
from relispline import simplify_pair, window_sweep, audit_ordered_event_window
from relispline.cli import main
from relispline.ordered_event_audit import classify_ordered_input

X=list(range(9));A=[-3,-2,-1,1,2,1,-1,-2,-3];B=[0]*9

def test_modes_remain_distinct_and_fixture_actual():
    for backend in ['filtered','fraction']:
        strict=simplify_pair(X,A,B,epsilon=.5,method='exact_sweep',backend=backend)
        old=simplify_pair(X,A,B,epsilon=.5,mode='event_window',delta=3,backend=backend)
        new=simplify_pair(X,A,B,epsilon=.5,mode='event_window_ordered',delta=3,backend=backend)
        assert strict['knot_count']==old['knot_count']==5
        assert 'windows_not_disjoint' in old['fallback_reasons']
        assert new['knot_count']==3 and new['optimal'] and new['validity']=='valid'
        assert new['requested_mode']==new['effective_mode']=='event_window_ordered'
        assert new['schema_version']==3 and new['audit']['max_crossing_displacement_exact']=='1/10'

def test_timeout_is_unknown_not_semantic_fallback():
    r=simplify_pair(X,A,B,epsilon=.5,mode='event_window_ordered',delta=30,time_limit=0,max_knots=2)
    assert r['status']=='unknown' and not r['optimal'] and r['audit']['valid']
    assert r['effective_mode']=='event_window_ordered' and not r['fallback_reasons']
    assert r['lower_bound']==3 and r['upper_bound']==9 and r['budget_status']=='infeasible'

def test_local_is_two_start_cost_included_not_global_claim():
    r=simplify_pair(X,A,B,epsilon=.5,mode='event_window_ordered',delta=3,method='local')
    assert r['audit']['valid'] and not r['optimal'] and r['optimality']=='unknown'
    assert len(r['solver']['stats']['starts'])==2
    assert r['solver']['stats']['all_start_costs_included']
    assert r['knot_count']==min(s['seed_knots']-s['removed'] for s in r['solver']['stats']['starts'])

def test_discrete_sweep_and_exact_monotonicity():
    r=window_sweep(X,A,B,epsilon=.5,deltas=[0,.125,1,1.5,2,3])
    assert [v['knot_count'] for v in r['rows']]==[5,3,3,3,3,3]
    assert all(v['optimal'] and v['audit']['valid'] for v in r['rows'])
    for ds in [[],[1,0],[0,0],list(range(33)),[False,1],[-1,1]]:
        with pytest.raises(ValueError):window_sweep(X,A,B,epsilon=.5,deltas=ds)

def test_audited_incumbent_carries_without_optimality(monkeypatch):
    import relispline
    actual=relispline.simplify_pair;calls=[]
    def substitute(*args,**kwargs):
        # Force the second search to terminate immediately, not a fake optimum.
        if calls:kwargs['time_limit']=0
        calls.append(kwargs['delta']);return actual(*args,**kwargs)
    monkeypatch.setattr(relispline,'simplify_pair',substitute)
    r=window_sweep(X,A,B,epsilon=.5,deltas=[.125,3])
    assert r['rows'][1]['knot_count']==3 and not r['rows'][1]['optimal']
    assert r['rows'][1]['status']=='unknown' and r['rows'][1]['incumbent_from_delta']==.125
    assert r['rows'][1]['solver']['upper_bound']==3 and r['rows'][1]['audit']['valid']
    assert r['rows'][1]['timing_seconds']['end_to_end']>=r['rows'][1]['timing_seconds']['solver_call_end_to_end']

def test_exact_dyadic_metamorphisms():
    base=simplify_pair(X,A,B,epsilon=.5,mode='event_window_ordered',delta=2)
    for xx,aa,bb,eps,delta in [(X,B,A,.5,2),([v*4+8 for v in X],A,B,.5,8),
                              (X,[v*2+16 for v in A],[v*2+16 for v in B],1,2)]:
        r=simplify_pair(xx,aa,bb,epsilon=eps,mode='event_window_ordered',delta=delta)
        assert r['knot_count']==base['knot_count'] and r['audit']['valid']

def test_rank_matching_even_when_both_roots_fit_both_windows():
    p=dict(x=[0,1,2,3,4],a=[-100,-1,1,-1,-100],b=[0]*5)
    q={k:[v[i] for i in [0,2,4]] for k,v in p.items()}
    r=audit_ordered_event_window(p,q,epsilon=100,delta=.6)
    assert r['valid'] and [e['event_id'] for e in r['event_matches']]==[0,1]
    assert not audit_ordered_event_window(p,q,epsilon=100,delta=.25)['valid']
    reverse={**p,'a':[-v for v in p['a']]}
    bad=audit_ordered_event_window(p,reverse,epsilon=300,delta=100)
    assert bad['event_count_equal'] and not bad['event_directions_preserved'] and not bad['valid']

def test_numeric_boundaries_and_scope():
    for value in [-1,math.inf,math.nan,True,2**53+1,F(1,10)]:
        with pytest.raises(ValueError):simplify_pair(X,A,B,epsilon=.5,mode='event_window_ordered',delta=value)
    p=dict(x=[0,1,2],a=[-2,0,1],b=[0,0,0])
    assert all(classify_ordered_input(p,delta=d)['event_type_supported'] for d in [0,.25,10])

def test_cli_independent_contract_and_sweep(tmp_path,capsys):
    source=tmp_path/'in.csv';out=tmp_path/'out.json';table=tmp_path/'table.csv'
    source.write_text('x,A,B\n'+''.join(f'{x},{a},0\n' for x,a in zip(X,A)))
    assert main(['compress',str(source),'--epsilon','.5','--mode','event_window_ordered','--delta','3','--out',str(out)])==0
    assert main(['audit',str(source),str(out),'--epsilon','.5'])==1
    assert main(['audit',str(source),str(out),'--epsilon','.5','--mode','event_window_ordered','--delta','3'])==0
    assert main(['window-sweep',str(source),'--epsilon','.5','--deltas','0','.125','3','--out',str(out),'--csv-out',str(table),'--force'])==0
    assert [r['knot_count'] for r in json.loads(out.read_text())['rows']]==[5,3,3]
    assert 'max_displacement_exact' in table.read_text()
    assert main(['window-sweep',str(source),'--epsilon','.5','--deltas','0','3','--out',str(out),'--force','--time-limit','0'])==3
    capsys.readouterr()
