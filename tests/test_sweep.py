"""Solver plumbing and filtered/reference agreement; audit tests are separate."""
from itertools import product
import math

import numpy as np
import pytest

from relispline.audit import audit_pair_reference
from relispline.core import compute_indices
from relispline.sweep import all_edge_decisions,solve_sweep


@pytest.mark.parametrize("backend",["fraction","filtered"])
def test_sweep_reference_minimum_and_audit(backend):
    data = {"x":[0,1,2,4,7,8],"a":[0,1,0,2,1,3],"b":[2,3,2,4,3,5]}
    result = solve_sweep(**data,epsilon=0.75,backend=backend)
    selected = {k:[v[i] for i in result["indices"]] for k,v in data.items()}
    assert audit_pair_reference(data,selected,epsilon=0.75)["valid"]
    assert len(result["indices"]) == len(compute_indices(**data,epsilon=0.75,method="exact"))
    assert result["optimal"] and result["status"] == "complete"
    assert result["lower_bound"] == result["upper_bound"] == len(result["indices"])


@pytest.mark.parametrize("seed",range(8))
def test_all_edges_filtered_fraction_and_old_exact(seed):
    rng = np.random.default_rng(823001+seed)
    n = 9
    x = np.cumsum(rng.integers(1,9,n))/8
    a = rng.uniform(-3,3,n) if seed%2 else rng.integers(-5,6,n)/8
    b = a+rng.uniform(.1,2,n) if seed%3 else rng.integers(-3,4,n)/8
    for epsilon in (0,.125,1,20):
        exact = list(all_edge_decisions(x,a,b,epsilon,backend="fraction"))
        assert list(all_edge_decisions(x,a,b,epsilon,backend="filtered")) == exact
        result = solve_sweep(x,a,b,epsilon)
        assert len(result["indices"]) == len(compute_indices(x,a,b,epsilon,method="exact"))


def test_systematic_small_sign_patterns():
    for values in product((-1,0,1),repeat=4):
        x,a,b = [0,1,3,4],list(values),[0]*4
        assert list(all_edge_decisions(x,a,b,10)) == list(all_edge_decisions(x,a,b,10,backend="fraction"))


@pytest.mark.parametrize("data,epsilon",[
    (([-1e308,0,1e308],[-1e308,0,1e308],[0,0,0]),0),
    (([0,math.ulp(0.0),2*math.ulp(0.0)],[0,1,0],[2,3,2]),1),
    (([0,1,2],[1e308,-1e308,1e308],[1e308,1e308,1e308]),1e308),
    (([0,3,7],[0,0,1],[2,2,3]),float(3/7)),
    (([0,3,7],[0,0,1],[2,2,3]),math.nextafter(float(3/7),math.inf)),
    (([0,1,2],[-math.ulp(0.0),math.ulp(0.0),-math.ulp(0.0)],[0,0,0]),0),
])
def test_extreme_filtered_enclosures(data,epsilon):
    assert list(all_edge_decisions(*data,epsilon)) == list(all_edge_decisions(*data,epsilon,backend="fraction"))
    result = solve_sweep(*data,epsilon)
    original = dict(zip(("x","a","b"),data))
    simple = {key:[values[i] for i in result["indices"]] for key,values in original.items()}
    assert audit_pair_reference(original,simple,epsilon=epsilon)["valid"]


def test_failed_endpoint_does_not_stop_later_feasible_edge():
    # Error at point 1 is 1.5 for endpoint 2, but only 1 for endpoint 3.
    x,a,b = [0,1,2,3],[0,1,-1,0],[2,3,1,2]
    decisions = {(i,j):ok for i,j,ok in all_edge_decisions(x,a,b,1)}
    assert not decisions[0,2] and decisions[0,3]
    assert decisions == {(i,j):ok for i,j,ok in all_edge_decisions(x,a,b,1,backend="fraction")}


def test_zero_time_limit_reports_feasible_upper_bound_not_optimum():
    data = {"x":[0,1,2,3],"a":[0,1,0,1],"b":[2,3,2,3]}
    result = solve_sweep(**data,epsilon=.1,time_limit=0)
    assert result["status"] == "unknown" and result["reason"] == "time_limit"
    assert not result["optimal"] and result["indices"] == [0,1,2,3]
    assert result["lower_bound"] == 2 and result["upper_bound"] == 4
    assert result["stats"]["rows_completed"] == 0


def test_two_point_bound_proves_optimality_and_no_graph_storage():
    result = solve_sweep(np.arange(130),np.zeros(130),np.ones(130),0)
    assert result["indices"] == [0,129] and result["optimal"]
    assert result["reason"] == "lower_bound_met"
    assert result["stats"]["rows_completed"] == 1
    assert "edges" not in result


@pytest.mark.parametrize("limit",[-1,math.inf,math.nan,True,"1"])
def test_invalid_time_limit(limit):
    with pytest.raises(ValueError,match="time_limit"):
        solve_sweep([0,1],[0,0],[1,1],0,time_limit=limit)


def test_invalid_backend():
    with pytest.raises(ValueError,match="backend"):
        solve_sweep([0,1],[0,0],[1,1],0,backend="tolerant")


@pytest.mark.parametrize("vectorized",[False,True])
def test_private_relation_hook_is_opt_in_and_composes_with_shape(vectorized):
    class AdjacentOnly:
        policy = "test_adjacent_only"
        def permits(self,i,j):
            return j == i+1
    policy = AdjacentOnly()
    if vectorized:
        policy.permits_many = lambda i,endpoints:endpoints == i+1
    data = ([0,1,2,3],[0,1,2,3],[2,3,4,5],0)
    assert solve_sweep(*data)["indices"] == [0,3]
    result = solve_sweep(*data,_relation=policy)
    assert result["indices"] == [0,1,2,3] and result["optimal"]
    assert result["relation_policy"] == "test_adjacent_only"
    assert result["stats"]["relation_external_checks"] > 0
    assert all(ok == (j == i+1) for i,j,ok in all_edge_decisions(*data,_relation=policy))
