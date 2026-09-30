import pytest
from relispline import simplify_many,audit_many
from relispline.many_graph import ShapeGraph
from relispline.sweep import _Deadline

X=[0,1,2,5,8];YS=[[0,-2,1,0,1],[-1,0,1,1,0]]

def test_anytime_node_bound_resume_and_zero_time():
    for limit in [0,1,3]:
        r=simplify_many(X,YS,epsilon=1,max_nodes=limit,method='witness_scalar')
        assert r['audit']['valid'] and r['lower_bound']<=9<=r['upper_bound']
        resumed=simplify_many(X,YS,epsilon=1,incumbent=r,method='witness_scalar')
        assert resumed['optimal'] and resumed['total_vertices']==9
    r=simplify_many(X,YS,epsilon=1,time_limit=0)
    assert r['status']=='unknown' and r['audit']['valid'] and not r['fallback_to_old_mode']
    assert r['lower_bound']==4 and r['upper_bound']==10

def test_interrupted_low_level_keeps_unexpanded_parent_bound(monkeypatch):
    original=ShapeGraph.shortest;calls=0
    def interrupted(self,*args,**kwargs):
        nonlocal calls
        calls+=1
        if calls==4:raise _Deadline
        return original(self,*args,**kwargs)
    monkeypatch.setattr(ShapeGraph,'shortest',interrupted)
    r=simplify_many(X,YS,epsilon=1,method='cbs')
    assert r['status']=='unknown' and r['lower_bound']<=9<=r['upper_bound'] and r['audit']['valid']

def test_memory_exhaustion_and_point_budget_are_separate_from_validity():
    for kwargs in [{'graph_memory_bytes':0},{'state_memory_bytes':0}]:
        r=simplify_many(X,YS,epsilon=1,max_vertices=3,**kwargs)
        assert r['validity']=='valid' and r['status']=='unknown' and r['budget_status']=='infeasible'
        assert r['lower_bound']<=9<=r['upper_bound']

def test_margin_equality_is_not_certified_and_components_are_static():
    r=simplify_many([0,1,2],[[0,1,0],[1,2,1],[20,20,20]],epsilon=[0,1,0])
    st=r['solver']['stats']
    assert [0,1] not in [v['pair'] for v in st['shape_margin_certificates']]
    assert st['components']==[[0,1],[2]] and r['optimal'] and r['audit']['valid']

def test_supplied_incumbent_is_reaudited_under_explicit_rules():
    r=simplify_many([0,1,2],[[0,2,0],[1,3,1]],epsilon=[0,2],relations=[])
    assert r['audit']['valid']
    with pytest.raises(ValueError,match='incumbent'):simplify_many([0,1,2],[[0,2,0],[1,3,1]],epsilon=[0,2],incumbent=r)

def test_whole_audit_and_old_modes_keep_separate_models():
    x=list(range(9));ys=[[2 if i==2 else 0 for i in x],[20+(2 if i==6 else 0) for i in x]]
    r=simplify_many(x,ys,epsilon=0)
    assert not r['audit']['common_indices_contract'] and r['audit']['independent_original_contract']
    assert r['total_vertices']==10 and r['union_timestamps']==8
