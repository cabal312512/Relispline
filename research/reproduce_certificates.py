"""Small audited computations with the published certificate engine, no download."""
import argparse,csv,json,time
from pathlib import Path
from relispline.certificates import certify_vertices,compress_certified,decode_certified
from relispline.certificates.api import _data
from relispline.certificates.audit import audit
from relispline.certificates.witness import verify_witness

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--evidence',type=Path);args=p.parse_args()
    if args.out.exists():raise FileExistsError(args.out)
    cases=[('irregular',dict(x=[0,.125,1,4],series=[[-1,0,1,0],[0,0,0,0]],epsilon=[0,1]))]
    with (ROOT/'examples/bytes.csv').open(encoding='utf-8-sig') as stream:rows=list(csv.DictReader(stream))
    cases.append(('byte-example',dict(x=[float(r['x']) for r in rows],series={name:[float(r[name]) for r in rows] for name in ['A','B','C']},epsilon=[2,0,0])))
    if args.evidence:
        record=json.loads((args.evidence/'data/eeg-new-S016.json').read_text(encoding='utf-8'))['input']
        cases.append(('published-EEG-32',dict(x=record['x'][:32],series=[y[:32] for y in record['series']],epsilon=record['epsilon'],names=record['names'])))
    start=time.perf_counter();records=[]
    for name,kwargs in cases:
        d=_data(**kwargs);certificate=certify_vertices(**kwargs,core_budget=5)
        witness=verify_witness(d,certificate['upper_spans'],certificate['certificate'])
        assert witness['forced_indices']==certificate['forced_indices']
        for method in ['full_graph_none','full_graph_endpoints','pregraph_closure']:
            blob,report=compress_certified(**kwargs,method=method,core_budget=5)
            assert audit(d,decode_certified(blob),metrics=False)['valid']
            assert report['candidate']['L']<=report['candidate']['P']
            assert len(blob)<=report['baseline_bytes']
            records.append(dict(case=name,method=method,certificate=certificate,witness=witness,result=report))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x',encoding='utf-8') as stream:json.dump(dict(passed=True,seconds=time.perf_counter()-start,records=records,purpose='Fresh representative checks; not new cohort evidence or replacement timings'),stream,indent=2);stream.write('\n')
    print(json.dumps({'passed':True,'method_calls':len(records),'seconds':time.perf_counter()-start}))


if __name__=='__main__':main()
