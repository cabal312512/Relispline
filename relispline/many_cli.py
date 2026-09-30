"""Multi-column commands, deliberately separate from legacy pair semantics."""
import csv,io,json
from pathlib import Path
from .live import _number

def read_many_csv_text(text,columns=None,x='x',max_points=None):
    if not isinstance(text,str):raise ValueError('CSV must be text')
    reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff')),strict=True);header=reader.fieldnames
    if not header or len(header)!=len(set(header)) or any(not v for v in header):raise ValueError('CSV requires a unique nonempty header')
    columns=[v for v in header if v!=x] if columns is None else columns
    if not isinstance(columns,(tuple,list)) or not 2<=len(columns)<=8 or len(set(columns))!=len(columns) or x in columns:raise ValueError('select 2..8 distinct curve columns, separate from time')
    if any(v not in header for v in [x,*columns]):raise ValueError('selected column is absent from CSV')
    axis=[];ys=[[] for _ in columns]
    for line,row in enumerate(reader,2):
        if None in row or any(row[c] is None for c in [x,*columns]):raise ValueError(f'CSV row {line}: malformed row')
        if max_points is not None and len(axis)>=max_points:raise ValueError(f'CSV exceeds {max_points} points')
        axis.append(_number(row[x],line,x))
        for c,y in zip(columns,ys):y.append(_number(row[c],line,c))
    return {'x':axis,'series':ys,'names':list(columns)}

def read_many_csv(path,columns=None,x='x'):
    return read_many_csv_text(Path(path).read_text(encoding='utf-8-sig'),columns,x)

def parse_relations(text):
    if text=='all':return 'all'
    if text=='none':return []
    pairs=[v.split(':') for v in text.split(',')]
    if any(len(v)!=2 or not all(v) for v in pairs):raise ValueError('relations: all, none, or A:B,A:C')
    return pairs

def add_commands(commands,epsilon_type):
    for action in ['compress-many','audit-many']:
        p=commands.add_parser(action,help='independent-grid strict 2..8 curves')
        p.add_argument('input',type=Path)
        if action=='audit-many':p.add_argument('result',type=Path)
        p.add_argument('--columns',required=True,nargs='+');p.add_argument('--x',default='x')
        p.add_argument('--epsilon',required=True,nargs='+',type=epsilon_type,help='one shared bound or one bound per selected curve')
        p.add_argument('--relations',default='all',help='all, none, or comma-separated name:name pairs; audit never trusts file metadata')
        p.add_argument('--out',type=Path,required=action=='compress-many');p.add_argument('--force',action='store_true')
        if action=='compress-many':
            p.add_argument('--representation',choices=['independent_original','common_original'],default='independent_original')
            p.add_argument('--method',choices=['cbs','cbs_enhanced','witness_scalar','witness_search','local','common_exact'],default='witness_search')
            p.add_argument('--time-limit',type=epsilon_type,default=5);p.add_argument('--max-nodes',type=int,default=2000)
            p.add_argument('--binary-out',type=Path);p.add_argument('--html-out',type=Path)

def run(args):
    from . import simplify_many,audit_many
    from .cli import _check_out,_write_json,_refuse_constant
    from .many_codec import encode_many,decode_many,binary_sizes
    data=read_many_csv(args.input,args.columns,args.x);eps=args.epsilon[0] if len(args.epsilon)==1 else args.epsilon
    pairs=parse_relations(args.relations)
    if args.command=='audit-many':
        raw=args.result.read_bytes()
        result=decode_many(raw) if raw[:4]==b'CG04' else json.loads(raw.decode('utf-8-sig'),parse_constant=_refuse_constant)
        report=audit_many(data,result,epsilon=eps,relations=pairs)
        if args.out:_write_json(_check_out(args.out,args.force,[args.input,args.result]),report,force=args.force)
        print(json.dumps(report,ensure_ascii=False,allow_nan=False));return 0 if report['valid'] else 1
    outputs=[p for p in [args.out,args.binary_out,args.html_out] if p is not None]
    if len(set(p.resolve() for p in outputs))!=len(outputs):raise ValueError('output paths must be distinct')
    for p in outputs:_check_out(p,args.force,[args.input])
    result=simplify_many(**data,epsilon=eps,relations=pairs,representation=args.representation,method=args.method,time_limit=args.time_limit,max_nodes=args.max_nodes)
    blob=encode_many(result);decoded=decode_many(blob)
    if not audit_many(data,decoded,epsilon=eps,relations=pairs)['valid']:raise RuntimeError('binary audit failed')
    result['binary']=binary_sizes(result,blob)
    html=None
    if args.html_out:
        from .many_view import export_result_html
        html=export_result_html(data,result)
    _write_json(args.out,result,force=args.force)
    if args.binary_out:
        args.binary_out.parent.mkdir(parents=True,exist_ok=True)
        with args.binary_out.open('wb' if args.force else 'xb') as f:f.write(blob)
    if args.html_out:
        args.html_out.parent.mkdir(parents=True,exist_ok=True)
        with args.html_out.open('w' if args.force else 'x',encoding='utf-8') as f:f.write(html)
    print(json.dumps({'out':str(args.out.resolve()),'validity':result['validity'],'optimal':result['optimal'],'vertices':result['total_vertices'],'bounds':[result['lower_bound'],result['upper_bound']],'bytes':len(blob)}))
    return 3 if result['status']=='unknown' else 0
