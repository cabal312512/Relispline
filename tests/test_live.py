"""Actual CSV-to-Python computation and loopback HTTP boundary checks."""
from http.client import HTTPConnection
import json
import math
import threading
import xml.etree.ElementTree as ET

import pytest

from relispline.live import MAX_BYTES, SAMPLE_CSV, compute_comparison, create_server, parse_csv_text


@pytest.mark.parametrize("csv_text,expected",[
    ("A,B\n1,2\n3,4\n",{"x":[0.,1.],"a":[1.,3.],"b":[2.,4.]}),
    ("\ufeff0,1,2\n3,4,5\n",{"x":[0.,3.],"a":[1.,4.],"b":[2.,5.]}),
    ("time,left,right\n0,1,2\n3,4,5\n",{"x":[0.,3.],"a":[1.,4.],"b":[2.,5.]}),
])
def test_csv_two_or_three_numeric_columns(csv_text,expected):
    assert parse_csv_text(csv_text) == expected


@pytest.mark.parametrize("text,match",[
    ("A,B\n9007199254740993,0\n0,1\n","integer"),
    ("A,B\n9.007199254740993e15,0\n0,1\n","integer"),
    ("A,B\n1e-999,0\n0,1\n","underflow"),
    ("A,B\nNaN,0\n0,1\n","finite"),
    ("x,A,B\n1,0,2\n1,1,3\n","increasing"),
    ("A,B\n1,,3\n1,2\n","fields"),
    ("A,A\n1,2\n3,4\n","unique"),
    ("x,A,B,C\n0,1,2,3\n","columns"),
    ("A,B\n"+"1,2\n"*2049,"2048"),
])
def test_csv_rejects_silent_damage_and_limit_violations(text,match):
    with pytest.raises(ValueError,match=match):
        parse_csv_text(text)


def test_actual_contract_comparison_and_strict_cache():
    cache = {}
    request = {"csv":SAMPLE_CSV,"epsilon":.2,"delta":.3}
    shifted = compute_comparison(request,cache)
    assert not shifted["strict_cached"]
    assert shifted["strict"]["knot_count"] == 4
    assert shifted["event_window"]["knot_count"] == 2
    event = shifted["display_events"][0]
    assert event["displacement_exact"] == "4/15" and event["within_delta"]
    pinned = compute_comparison({**request,"delta":0},cache)
    assert pinned["strict_cached"] and pinned["strict"] is shifted["strict"]
    assert pinned["event_window"]["knot_count"] == 4
    assert pinned["event_window"]["effective_mode"] == "strict"
    assert pinned["display_events"][0]["displacement_exact"] == "0"
    assert pinned["event_window"]["audit"]["valid"]
    assert shifted["strict"]["optimal"] and shifted["event_window"]["optimal"]


def test_display_scaling_is_finite_at_extreme_binary64_ranges():
    large = int(1e308)  # Exact decimal spelling required by the CSV integer policy.
    result = compute_comparison({"csv":f"x,A,B\n-{large},-{large},0\n{large},{large},0\n","epsilon":0,"delta":0})
    for chart in result["charts"].values():
        svg = ET.fromstring(chart)
        for element in svg.iter():
            for name,value in element.attrib.items():
                if name in ("x","y","x1","x2","y1","y2","cx","cy","width","height"):
                    assert math.isfinite(float(value))
                if name == "points":
                    assert all(math.isfinite(float(v)) for point in value.split() for v in point.split(","))


@pytest.fixture(scope="module")
def server():
    instance = create_server(port=0)
    thread = threading.Thread(target=lambda:instance.serve_forever(poll_interval=.02),daemon=True)
    thread.start()
    yield instance
    instance.shutdown()
    instance.server_close()
    thread.join(timeout=2)
    assert not thread.is_alive()


def request(server,method,path,body=None,headers=None):
    connection = HTTPConnection("127.0.0.1",server.server_port,timeout=15)
    try:
        connection.request(method,path,body=body,headers=headers or {})
        response = connection.getresponse()
        return response.status,dict(response.getheaders()),response.read()
    finally:
        connection.close()


def test_http_page_and_real_python_recomputation(server):
    status,headers,body = request(server,"GET","/")
    assert status == 200 and headers["Content-Type"].startswith("text/html")
    page = body.decode()
    assert "fetch('/api/simplify'" in page
    assert 'id="delta-slider"' in page and 'id="language"' in page
    assert "https://" not in page
    assert "connect-src 'self'" in headers["Content-Security-Policy"]
    content = json.dumps({"csv":SAMPLE_CSV,"epsilon":.2,"delta":.3})
    status,_,body = request(server,"POST","/api/simplify",content,{"Content-Type":"application/json","Origin":f"http://127.0.0.1:{server.server_port}"})
    result = json.loads(body)
    assert status == 200 and result["event_window"]["knot_count"] == 2
    assert result["event_window"]["audit"]["valid"]
    assert result["display_events"][0]["original_x_exact"] == "4/3"


@pytest.mark.parametrize("headers",[
    {"Host":"evil.example"},
    {"Origin":"https://evil.example"},
    {"Origin":"null"},
])
def test_http_rejects_nonlocal_authority_and_cross_origin(server,headers):
    assert request(server,"GET","/",headers=headers)[0] == 403


def test_http_rejects_other_loopback_origin(server):
    headers = {"Origin":f"http://localhost:{server.server_port}"}
    assert request(server,"GET","/",headers=headers)[0] == 403


def test_http_input_boundaries_and_busy_state(server):
    assert request(server,"GET","/../../README.md")[0] == 404
    assert request(server,"POST","/api/simplify","{}",{"Content-Type":"text/plain"})[0] == 415
    assert request(server,"POST","/api/simplify","",{"Content-Type":"application/json","Content-Length":str(MAX_BYTES+1)})[0] == 413
    assert request(server,"POST","/api/simplify",'{"epsilon":NaN}',{"Content-Type":"application/json"})[0] == 400
    assert request(server,"POST","/api/simplify",'{"path":"README.md"}',{"Content-Type":"application/json"})[0] == 400
    lossy_integer = json.dumps({"csv":SAMPLE_CSV,"epsilon":9007199254740993,"delta":0})
    assert request(server,"POST","/api/simplify",lossy_integer,{"Content-Type":"application/json"})[0] == 400
    server.compute_lock.acquire()
    try:
        status,_,body = request(server,"POST","/api/simplify","{}",{"Content-Type":"application/json"})
        assert status == 503 and json.loads(body)["error"] == "busy"
    finally:
        server.compute_lock.release()


def test_server_never_binds_an_external_interface():
    with pytest.raises(ValueError,match="127.0.0.1"):
        create_server(host="0.0.0.0")
