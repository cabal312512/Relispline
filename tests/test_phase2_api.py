import json
import argparse
import math
from fractions import Fraction

import numpy as np
import pytest

from relispline import simplify_pair, audit_event_window, delta_from_pixels
from relispline.cli import main, _epsilon


def test_large_strict_complete_and_anytime_bounds():
    x = np.arange(256)
    a = np.zeros(256)
    b = np.ones(256)
    result = simplify_pair(x,a,b,epsilon=0,method="exact_sweep",max_knots=2)
    assert result["optimal"] and result["knot_count"] == 2
    assert result["lower_bound"] == result["upper_bound"] == 2
    assert result["audit"]["valid"] and result["effective_mode"] == "strict"
    stopped = simplify_pair(x,a,b,epsilon=0,method="exact_sweep",max_knots=2,time_limit=0)
    assert stopped["status"] == "unknown" and not stopped["optimal"]
    assert stopped["audit"]["valid"] and stopped["indices"] == list(range(256))
    assert stopped["budget_status"] == "unknown"
    assert stopped["lower_bound"] <= 2 <= stopped["upper_bound"]


def test_window_public_and_zero_delta_strict():
    x,a,b = [0,1,2,3],[-2,-1,2,3],[0,0,0,0]
    result = simplify_pair(x,a,b,epsilon=1,mode="event_window",delta=.5)
    assert result["mode"] == result["effective_mode"] == "event_window"
    assert result["method"] == "exact_sweep" and result["optimal"]
    assert result["audit"]["valid"]
    assert result["audit"]["event_matches"]
    zero = simplify_pair(x,a,b,epsilon=1,mode="event_window",delta=0)
    strict = simplify_pair(x,a,b,epsilon=1,method="exact_sweep")
    assert zero["effective_mode"] == "strict"
    assert zero["knot_count"] == strict["knot_count"]
    assert "delta_zero" in zero["fallback_reasons"]


@pytest.mark.parametrize("options", [
    {"mode":"implicit_relaxed"},{"delta":1},{"mode":"event_window","delta":-1},
    {"mode":"event_window","delta":True},{"mode":"event_window","delta":math.inf},
    {"mode":"event_window","delta":2**53+1},
    {"mode":"event_window","delta":Fraction(1,3)},
    {"mode":"event_window","method":"corridor","delta":.1},
    {"mode":"event_window","method":"local","backend":"fraction","delta":.1},
    {"backend":"wrong"},{"time_limit":0},{"backend":"fraction"},
])
def test_contract_options_never_silently_ignored(options):
    with pytest.raises(ValueError):
        simplify_pair([0,1,2],[0,0,0],[1,1,1],epsilon=0,**options)


def test_pixel_conversion_conservative_exact_arithmetic():
    assert delta_from_pixels(0,100,1000,2) <= .2
    result = delta_from_pixels(0,1,3,1)
    assert Fraction(result) <= Fraction(1,3)
    assert Fraction(math.nextafter(result,math.inf)) > Fraction(1,3)
    assert delta_from_pixels(-1e308,1e308,1000,1) > 0
    assert delta_from_pixels(0,math.ulp(0.0),2,1) == 0
    for values in ((0,1,0,1),(0,1,1,-1),(1,0,1,1),(0,1,1,True)):
        with pytest.raises(ValueError):
            delta_from_pixels(*values)


def test_cli_window_uses_explicit_audit_contract(tmp_path,capsys):
    source = tmp_path/"pair.csv"
    source.write_text("x,A,B\n0,-2,0\n1,-1,0\n2,2,0\n3,3,0\n",encoding="utf-8")
    target = tmp_path/"result.json"
    assert main(["compress",str(source),"--epsilon","1","--mode","event_window","--delta","0.5","--out",str(target)]) == 0
    result = json.loads(target.read_text(encoding="utf-8"))
    assert result["audit"]["valid"] and result["optimal"]
    assert main(["audit",str(source),str(target),"--epsilon","1","--mode","event_window","--delta","0.5"]) == 0
    assert main(["audit",str(source),str(target),"--epsilon","1"]) == 1
    stopped = tmp_path/"stopped.json"
    assert main(["compress",str(source),"--epsilon","1","--method","exact_sweep","--time-limit","0","--out",str(stopped)]) == 3
    assert json.loads(stopped.read_text())["audit"]["valid"]


def test_exact_budget_infeasible_is_still_valid_data():
    result = simplify_pair([0,1,2],[0,1,0],[2,3,2],epsilon=0,method="exact_sweep",max_knots=2)
    assert result["optimal"] and result["audit"]["valid"]
    assert result["budget_status"] == "infeasible" and result["lower_bound"] == 3


def test_extreme_options_are_clean_input_errors():
    with pytest.raises(argparse.ArgumentTypeError):
        _epsilon("1e-9999999999999999999")
    with pytest.raises(ValueError):
        simplify_pair([0,1],[0,0],[1,1],epsilon=0,method="exact_sweep",time_limit=10**1000)
    with pytest.raises(ValueError):
        simplify_pair([0,1],[0,0],[1,1],epsilon=0,delta=np.bool_(False))
