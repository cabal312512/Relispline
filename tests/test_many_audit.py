import pytest
from relispline.many_audit import audit_many
from relispline.many_input import validate_many,output_curves

def audit(x,ys,ids,epsilon,relations='all'):
    return audit_many({'x':x,'series':ys},output_curves(x,ys,ids,[f'C{i}' for i in range(len(ys))]),epsilon=epsilon,relations=relations)

def test_independent_exact_triangle_representation_and_old_auditor():
    x=list(range(17));ys=[[20*c+(2 if i==4*c+2 else 0) for i in x] for c in range(4)]
    ids=[[0,4*c+1,4*c+2,4*c+3,16] for c in range(4)]
    r=audit(x,ys,ids,0)
    assert r['valid'] and r['total_vertices']==20 and not r['common_indices_contract']
    assert len(r['relations'])==6 and r['protects_all_pairs']

def test_independent_selection_can_invent_equality_and_sparse_scope_is_explicit():
    x=[0,1,2];ys=[[0,2,0],[1,3,1]];ids=[[0,1,2],[0,2]]
    r=audit(x,ys,ids,2)
    assert not r['valid'] and not r['relation_preserved'] and r['error_within_bound']
    assert r['witness']['x_exact']=='1/2'
    r=audit(x,ys,ids,2,[])
    assert r['valid'] and not r['protects_all_pairs'] and r['protected_relations']==[]

@pytest.mark.parametrize('ys',[[[1,0,1],[0,0,0]],[[0,0,1,0],[0,0,0,0]],[[0,1,0],[0,1,0]],[[-1,0,1],[1,0,-1],[0,0,0]]])
def test_contacts_overlaps_endpoints_and_multiple_equality(ys):
    n=len(ys[0]);x=list(range(n));full=[list(range(n)) for _ in ys]
    assert audit(x,ys,full,0)['valid']
    shortened=[[0,n-1] for _ in ys]
    if ys[0]!=ys[1]:assert not audit(x,ys,shortened,2)['valid'] or len(ys)>2

def test_per_curve_epsilon_and_declared_indices_are_checked():
    x=[0,1,2];ys=[[0,1,0],[4,5,4]];ids=[[0,2],[0,1,2]]
    assert audit(x,ys,ids,[1,0])['valid']
    assert not audit(x,ys,ids,[0,1])['valid']
    c=output_curves(x,ys,ids,['A','B']);c[0]['indices']=[0,1]
    assert not audit_many({'x':x,'series':ys},c,epsilon=[1,0])['valid']

def test_extreme_close_signs_and_source_violations():
    x=[0,1,2];tiny=float.fromhex('0x0.0000000000001p-1022')
    for ys in [[[tiny,tiny,tiny],[0,0,0]],[[-1e308,0,1e308],[1e308,0,-1e308]]]:
        assert audit(x,ys,[[0,2],[0,2]],0)['valid']
    c=[{'x':[0,2],'y':[0,1]},{'x':[0,2],'y':[1,2]}]
    assert not audit_many({'x':x,'series':[[0,0,0],[1,1,1]]},c,epsilon=2)['source_vertices_preserved']

@pytest.mark.parametrize('extra',[{'relations':[(0,0)]},{'relations':[(0,2)]},{'relations':[(False,1)]},{'relations':[(0,1),(1,0)]},{'epsilon':[0,False]},{'epsilon':[0]},{'names':['A','A']}])
def test_strict_input_validation(extra):
    with pytest.raises(ValueError):validate_many([0,1],[[0,0],[1,1]],**({'epsilon':0}|extra))
