"""Small actual runs, separate from historical measurements. No network access."""
import argparse,csv,json,time,sys
from pathlib import Path
from relispline import simplify_pair,simplify_many,simplify_bytes,compress_bytes,audit_bytes,audit_many
from relispline.byte_codec import encode_bytes,decode_bytes,unwrap_zlib
ROOT=Path(__file__).resolve().parents[1]
def read(name):
    with (ROOT/'examples'/name).open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f));names=[n for n in rows[0] if n!='x']
    return [float(r['x']) for r in rows],{n:[float(r[n]) for r in rows] for n in names}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=ROOT/'out/representative.json');args=ap.parse_args()
    if args.out.exists():raise FileExistsError(args.out)
    start=time.perf_counter();records=[]
    x,s=read('bytes.csv');original={'x':x,'series':s}
    point=simplify_many(x,s,epsilon=[2,0,0],time_limit=5)
    a=simplify_bytes(x,s,epsilon=[2,0,0],method='best_response',time_limit=5)
    b=simplify_bytes(x,s,epsilon=[2,0,0],method='joint',time_limit=5)
    for name,r in [('point',point),('br',a),('joint',b)]:
        encoded=encode_bytes(r,'shared_events_fixed');decoded=decode_bytes(encoded)
        assert audit_bytes(original,decoded,epsilon=[2,0,0])['valid']
        assert audit_many(original,decoded,epsilon=[2,0,0])['valid']
        records.append({'case':'byte-counterexample','method':name,'vertices':r['total_vertices'],'bytes':len(encoded),'optimal':r['optimal'],'result':r})
    assert records[0]['vertices']==10 and records[0]['bytes']==231
    assert min(v['bytes'] for v in records[1:])==226
    blob,report=compress_bytes(x,s,epsilon=[2,0,0],mode='research',time_limit=5)
    assert blob and audit_bytes(original,decode_bytes(unwrap_zlib(blob)),epsilon=[2,0,0])['valid']
    records.append({'case':'byte-product','bytes':len(blob),'report':report})
    x,s=read('ordered.csv');a,b=s.values()
    rr=simplify_pair(x,a,b,epsilon=.5,mode='event_window_ordered',delta=3)
    assert rr['audit']['valid'] and rr['optimal'] and rr['knot_count']==3
    records.append({'case':'ordered-window','result':rr})
    x,s=read('staggered.csv');rr=simplify_many(x,s,epsilon=0,time_limit=5)
    assert audit_many({'x':x,'series':s},rr,epsilon=0)['valid']
    records.append({'case':'independent-points','result':rr})
    x,s=read('temperature.csv');s={k:v[:32] for k,v in s.items()};x=x[:32]
    blob,rr=compress_bytes(x,s,epsilon=.2,mode='fast',time_limit=5)
    assert blob and audit_bytes({'x':x,'series':s},decode_bytes(unwrap_zlib(blob)),epsilon=.2)['valid']
    records.append({'case':'temperature-development-32','bytes':len(blob),'result':rr})
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps({'purpose':'Fresh publication checks, not a replacement for historical benchmark timings','passed':True,'seconds':time.perf_counter()-start,'records':records},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':True,'cases':len(records),'seconds':time.perf_counter()-start}))
if __name__=='__main__':main()
