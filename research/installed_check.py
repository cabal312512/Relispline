"""Run outside the checkout with isolated Python to verify installed artifacts."""
import json,subprocess,sys,tempfile,os,importlib.metadata
from pathlib import Path
import relispline
from relispline import simplify_bytes,audit_bytes,compress_bytes
from relispline.byte_codec import decode_bytes,unwrap_zlib
def main():
    assert relispline.__version__==importlib.metadata.version('relispline')
    assert relispline.__version__==os.environ.get('RELEASE_VERSION',relispline.__version__)
    x=[0,1,2,3];ys={'A':[0,1,2,3],'B':[2,3,4,5]}
    r=simplify_bytes(x,ys,epsilon=0,time_limit=5)
    assert r['total_vertices']==4 and r['optimal']
    blob,report=compress_bytes(x,ys,epsilon=0,time_limit=5)
    assert audit_bytes({'x':x,'series':ys},decode_bytes(unwrap_zlib(blob)),epsilon=0)['valid']
    from relispline.live import build_live_html
    from relispline.many_view import build_many_html
    for page in [build_live_html(),build_many_html()]:
        assert 'Relispline' in page and 'data:image/svg+xml;base64,' in page
    cli=subprocess.run([sys.executable,'-I','-m','relispline','--help'],capture_output=True,text=True)
    assert cli.returncode==0 and 'compress-bytes' in cli.stdout
    from relispline.certificates import certify_vertices,compress_certified,decode_certified
    from relispline.certificates.audit import audit
    from relispline.certificates.api import _data
    cert=certify_vertices(x,ys,epsilon=0,core_budget=5)
    assert cert['point_lower_bound']==4
    coded,detail=compress_certified(x,ys,epsilon=0,core_budget=5)
    assert audit(_data(x,ys,0),decode_certified(coded),metrics=False)['valid']
    assert detail['delivered_bytes']<=detail['baseline_bytes']
    print(json.dumps({'passed':True,'version':relispline.__version__,'package_path':str(Path(relispline.__file__).resolve()),'decoded_audit':True,'cli':True,'packaged_assets':True}))
if __name__=='__main__':main()
