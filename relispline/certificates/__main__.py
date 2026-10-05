"""Separate research CLI; existing UI and default commands remain unchanged."""
import argparse,csv,json,sys
from pathlib import Path
from .api import _data,certify_vertices,compress_certified,decode_certified,METHODS


def read(path,columns):
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f);rows=list(reader)
        if not rows or not reader.fieldnames or 'x' not in reader.fieldnames:raise ValueError('CSV requires x and curve columns')
        names=columns or [v for v in reader.fieldnames if v!='x']
    return [float(r['x']) for r in rows],{name:[float(r[name]) for r in rows] for name in names}


def main():
    p=argparse.ArgumentParser(prog='python -m relispline.certificates')
    p.add_argument('command',choices=['certify','compress','audit']);p.add_argument('input',type=Path)
    p.add_argument('file',type=Path,nargs='?');p.add_argument('--columns',nargs='+')
    p.add_argument('--epsilon',type=float,nargs='+',required=True)
    p.add_argument('--core-budget',type=float,default=60);p.add_argument('--method',choices=METHODS,default='pregraph_closure')
    p.add_argument('--out',type=Path);p.add_argument('--report',type=Path);args=p.parse_args()
    try:
        x,series=read(args.input,args.columns);eps=args.epsilon[0] if len(args.epsilon)==1 else args.epsilon
        for dest in [args.out,args.report]:
            if dest and dest.exists():raise FileExistsError(dest)
        if args.command=='audit':
            from .audit import audit
            if not args.file:raise ValueError('audit requires a file')
            report=audit(_data(x,series,eps),decode_certified(args.file.read_bytes()),metrics=False)
            print(json.dumps(report));return 0 if report['valid'] else 1
        if not args.out:raise ValueError('--out is required')
        if args.command=='compress':
            blob,report=compress_certified(x,series,epsilon=eps,method=args.method,core_budget=args.core_budget)
        else:report=certify_vertices(x,series,epsilon=eps,core_budget=args.core_budget);blob=None
        args.out.parent.mkdir(parents=True,exist_ok=True)
        if blob is None:args.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        else:
            with args.out.open('xb') as f:f.write(blob)
        if args.report:
            args.report.parent.mkdir(parents=True,exist_ok=True)
            with args.report.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2);f.write('\n')
        print(json.dumps({'out':str(args.out),'valid':report.get('valid'),'method':args.method}));return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(f'relispline certificates: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
