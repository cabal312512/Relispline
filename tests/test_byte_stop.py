"""Budget-contract regressions found by code review after the first freeze."""
import pytest
from relispline import simplify_bytes

@pytest.mark.parametrize('n',[2,9])
def test_global_endpoint_bound_stops_before_any_graph(monkeypatch,n):
    def forbidden(*args,**kwargs):raise AssertionError('graph built after global endpoint bound was attained')
    monkeypatch.setattr('relispline.bytes.ShapeGraph',forbidden)
    monkeypatch.setattr('relispline.byte_search.ShapeGraph',forbidden)
    r=simplify_bytes(list(range(n)),[list(range(n)),[i+10 for i in range(n)]],epsilon=0,method='joint',time_limit=5)
    assert r['optimal'] and r['total_vertices']==4 and r['lower_bound']==r['upper_bound']

def test_best_response_stops_at_global_bound_without_an_extra_sweep(monkeypatch):
    from relispline.byte_search import WeightedPaths
    original=WeightedPaths.shortest;conditional_calls=[]
    def wrapped(self,c,weights,on=0,off=0,allowed=None):
        if allowed is not None:conditional_calls.append(c)
        return original(self,c,weights,on,off,allowed)
    monkeypatch.setattr(WeightedPaths,'shortest',wrapped)
    r=simplify_bytes([0,1,2,3,4],[[0,1,2,1,0],[10,11,12,11,10]],epsilon=0,starts='original',method='best_response',time_limit=5)
    assert r['optimal'] and r['total_vertices']==6
    assert conditional_calls==[0,1]
