from fractions import Fraction as F
import pytest
from relispline.ordered_event_audit import audit_ordered_event_window as audit, classify_ordered_input

def pair(a,x=None,b=None):
    return dict(x=list(range(len(a))) if x is None else x,a=a,b=[0]*len(a) if b is None else b)
def subset(p,ids):return {k:[v[i] for i in ids] for k,v in p.items()}

def test_fixture_auditor_without_optimizer():
    p=pair([-3,-2,-1,1,2,1,-1,-2,-3]);q=subset(p,[0,4,8])
    for delta in [F(1,8),1,F(3,2),2,3,100]:
        r=audit(p,q,epsilon=F(1,2),delta=delta)
        assert r['valid'] and r['effective_mode']=='event_window_ordered'
        assert [m['simplified_x_exact'] for m in r['event_matches']]==['12/5','28/5']
        assert r['max_crossing_displacement_exact']=='1/10'
    assert not audit(p,q,epsilon=.5,delta=0)['valid']
    assert audit(p,q,epsilon=.5,delta=F(1,10))['valid']
    assert not audit(p,q,epsilon=.5,delta=F(1,10)-F(1,10000))['valid']

def test_vertex_crossings_preserved_and_removed():
    p=pair([-2,0,1]);q=subset(p,[0,2])
    assert audit(p,p,epsilon=0,delta=100)['valid']
    r=audit(p,q,epsilon=1,delta=.5)
    assert r['valid'] and r['event_matches'][0]['original_x_exact']=='1'
    assert r['event_matches'][0]['simplified_x_exact']=='4/3'

def test_event_loss_and_zero_output_forbidden():
    p=pair([-1,1,-1]);r=audit(p,subset(p,[0,2]),epsilon=2,delta=100)
    assert not r['valid'] and r['witness']['kind']=='event_count'
    p=pair([-1,0,1,0,-1]);r=audit(p,subset(p,[0,1,3,4]),epsilon=2,delta=100)
    assert not r['valid'] and r['witness']['kind']=='unsupported_output_event'
    p=pair([-1,0,1,-1]);r=audit(p,subset(p,[0,1,3]),epsilon=2,delta=100)
    assert not r['valid'] and r['witness']['kind']=='unsupported_output_event'

@pytest.mark.parametrize('a,reason', [([0,1,2],'endpoint_zero'),([1,0,1],'contact'),([-1,0,0,1],'overlap')])
def test_fallback_does_not_depend_on_positive_delta(a,reason):
    p=pair(a)
    for delta in [.001,1,1000]:
        r=audit(p,p,epsilon=0,delta=delta)
        assert r['valid'] and r['effective_mode']=='strict' and reason in r['fallback_reasons']
        assert not r['event_type_supported']

def test_sources_shapes_and_explicit_contract():
    p=pair([-1,1,-1]);q=pair([-1,1,-1],x=[0,.5,2])
    assert not audit(p,q,epsilon=10,delta=100)['valid']
    p=pair([-3,-2,-1,1,2,1,-1,-2,-3]);q=subset(p,[0,4,8])
    assert not audit(p,q,epsilon=0,delta=100)['valid']
    assert not audit(p,{'simplified':q,'mode':'strict','delta':100},epsilon=.5,delta=0)['valid']
    with pytest.raises(ValueError):audit(p,q,epsilon=.5,delta=-1)

def test_zero_crossings_and_extreme_values():
    for p in [pair([1,2,3]),pair([-5e-324,5e-324,-5e-324]),pair([-1e308,1e308,-1e308])]:
        assert audit(p,p,epsilon=0,delta=1e308)['valid']
    s=classify_ordered_input(pair([-1,0,1]),delta=100)
    assert s['event_type_supported'] and s['window_touches_domain'] and not s['fallback_reasons']
