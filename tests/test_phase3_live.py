import json
import threading
from http.client import HTTPConnection
from pathlib import Path
import pytest
from relispline.live import compute_comparison, compute_window_sweep, create_server, build_live_html

CSV=(Path(__file__).resolve().parents[1]/'examples/ordered.csv').read_text()

def test_new_live_contract_and_old_contract_remain_explicit():
    request=dict(csv=CSV,epsilon=.5,delta=3);cache={}
    old=compute_comparison(request,cache)
    new=compute_comparison({**request,'mode':'event_window_ordered'},cache)
    assert old['event_window']['knot_count']==5 and new['event_window']['knot_count']==3
    assert new['strict_cached'] and new['cache_key']==old['cache_key']
    assert new['event_window']['audit']['windows_intersect']
    assert new['event_window']['audit']['window_touches_domain']
    assert [e['event_id'] for e in new['display_events']]==[0,1]

def test_live_discrete_table_and_input_caps():
    r=compute_window_sweep(dict(csv=CSV,epsilon=.5,deltas=[0,.125,1.5,3]))
    assert [v['knot_count'] for v in r['rows']]==[5,3,3,3]
    with pytest.raises(ValueError):compute_window_sweep(dict(csv=CSV,epsilon=.5,deltas=list(range(9))))
    with pytest.raises(ValueError):compute_comparison(dict(csv=CSV,epsilon=.5,delta=3,mode='strict'))

def test_actual_http_ordered_sweep_and_packaged_dev_samples():
    server=create_server(port=0);thread=threading.Thread(target=lambda:server.serve_forever(poll_interval=.01));thread.start()
    connection=HTTPConnection('127.0.0.1',server.server_port,timeout=15)
    try:
        connection.request('POST','/api/window-sweep',json.dumps(dict(csv=CSV,epsilon=.5,deltas=[0,.125,3])),{'Content-Type':'application/json'})
        response=connection.getresponse();body=json.loads(response.read())
        assert response.status==200 and [r['knot_count'] for r in body['rows']]==[5,3,3]
        page=build_live_html();assert 'id="mode"' in page and 'id="example-data"' in page
        assert 'MIT-BIH' in page and 'data/phase3/final' not in page
    finally:
        connection.close();server.shutdown();server.server_close();thread.join(timeout=3)
    assert not thread.is_alive()
