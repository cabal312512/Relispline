import subprocess,sys
from pathlib import Path
from relispline.byte_product import compress_bytes
from relispline.byte_codec import decode_bytes,unwrap_zlib
from relispline.byte_audit import audit_bytes

def test_product_selects_actual_smallest_audited_file():
    x=list(range(9));ys=[[0,1,2,3,4,3,2,1,0],[100,103,106,104.5,103,101.5,100,104,108],[200,203,202,201,200,199,198,197,196]]
    for transport in ['none','zlib']:
        blob,r=compress_bytes(x,ys,epsilon=[2,0,0],mode='research',time_limit=5,transport=transport)
        assert len(blob)==min(c['file_bytes'] for c in r['candidates'] if c['validity']=='valid')
        assert not r['optimal'] and r['validity']=='valid'
        raw=unwrap_zlib(blob) if transport=='zlib' else blob
        assert audit_bytes({'x':x,'series':ys},decode_bytes(raw),epsilon=[2,0,0])['valid']

def test_zero_budget_does_not_fake_decode_audit():
    blob,r=compress_bytes([0,1],[[0,1],[2,3]],epsilon=0,time_limit=0)
    assert blob is None and r['validity']=='unknown'

def test_cli_bytes_offline_roundtrip(tmp_path):
    source=tmp_path/'input.csv';out=tmp_path/'out.cgz';report=tmp_path/'out.json'
    source.write_text('x,A,B\n0,0,3\n1,1,4\n2,2,5\n',encoding='utf-8')
    args=[sys.executable,'-m','relispline','compress-bytes',str(source),'--columns','A','B','--epsilon','0','--out',str(out),'--report',str(report)]
    r=subprocess.run(args,capture_output=True,text=True);assert r.returncode==0,r.stderr+r.stdout
    r=subprocess.run([sys.executable,'-m','relispline','audit-bytes',str(source),str(out),'--columns','A','B','--epsilon','0'],capture_output=True,text=True)
    assert r.returncode==0,r.stderr+r.stdout
    r=subprocess.run(args,capture_output=True,text=True);assert r.returncode!=0
