"""Regenerate complete CSV tables from saved observations; never run a solver."""
import argparse,csv,hashlib,json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--evidence',type=Path);args=p.parse_args()
    if args.out.exists():raise FileExistsError(args.out)
    args.out.mkdir(parents=True)
    counts={}
    for study in ['file-cost','certificates-r0','interruption-r1']:
        record=json.loads((ROOT/'results'/f'{study}.json').read_text(encoding='utf-8'))
        if args.evidence:
            archived=json.loads((args.evidence/'summaries'/f'{study}.json').read_text(encoding='utf-8'))
            assert archived==record,study
        summary=record['summary']
        tables={key:value for key,value in summary.items() if isinstance(value,list) and value and all(isinstance(row,dict) for row in value)}
        for name,rows in tables.items():
            keys=sorted(set().union(*(r.keys() for r in rows)))
            with (args.out/f'{study}-{name}.csv').open('x',newline='',encoding='utf-8') as stream:
                writer=csv.DictWriter(stream,fieldnames=keys);writer.writeheader()
                writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in row.items()} for row in rows)
            counts[f'{study}/{name}']=len(rows)
    (args.out/'index.json').write_text(json.dumps({'purpose':'Saved-data table regeneration, not new observations','tables':counts},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':True,'tables':counts,'archive_equality_checked':bool(args.evidence)}))


if __name__=='__main__':main()
