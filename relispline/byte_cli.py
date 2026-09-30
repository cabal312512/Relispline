"""CG05 commands, kept separate from the existing vertex commands."""
import json
from pathlib import Path
from .many_cli import read_many_csv,parse_relations
from .byte_codec import LAYOUTS,decode_bytes,unwrap_zlib
from .byte_audit import audit_bytes

def add_commands(commands,epsilon_type):
    for name in ['compress-bytes','audit-bytes']:
        p=commands.add_parser(name,help='strict 2..8 curves with an explicit encoded-byte objective')
        p.add_argument('input',type=Path)
        if name=='audit-bytes':p.add_argument('result',type=Path)
        p.add_argument('--columns',required=True,nargs='+');p.add_argument('--x',default='x')
        p.add_argument('--epsilon',type=epsilon_type,nargs='+',required=True);p.add_argument('--relations',default='all')
        p.add_argument('--out',type=Path,required=name=='compress-bytes');p.add_argument('--force',action='store_true')
        p.add_argument('--time-limit',type=epsilon_type,default=5)
        if name=='compress-bytes':
            p.add_argument('--mode',choices=['fast','research'],default='fast');p.add_argument('--method',choices=['best_response','joint'],default='best_response')
            p.add_argument('--layout',choices=['auto',*LAYOUTS],default='auto');p.add_argument('--transport',choices=['none','zlib'],default='zlib')
            p.add_argument('--report',type=Path)

def run(args):
    import time
    from .cli import _check_out,_write_json
    data=read_many_csv(args.input,args.columns,args.x);eps=args.epsilon[0] if len(args.epsilon)==1 else args.epsilon;pairs=parse_relations(args.relations)
    if args.command=='audit-bytes':
        blob=args.result.read_bytes();raw=unwrap_zlib(blob) if blob[:4]==b'CGZ1' else blob;r=decode_bytes(raw)
        report=audit_bytes(data,r,epsilon=eps,relations=pairs,deadline=time.perf_counter()+args.time_limit)
        if args.out:_write_json(_check_out(args.out,args.force,[args.input,args.result]),report,force=args.force)
        print(json.dumps(report,ensure_ascii=False));return 0 if report['valid'] else 3 if report['valid'] is None else 1
    outs=[p for p in [args.out,args.report] if p is not None]
    if len(set(p.resolve() for p in outs))!=len(outs):raise ValueError('output paths must differ')
    for p in outs:_check_out(p,args.force,[args.input])
    from .byte_product import compress_bytes
    blob,report=compress_bytes(**data,epsilon=eps,relations=pairs,time_limit=args.time_limit,mode=args.mode,method=args.method,transport=args.transport,layout=args.layout)
    if blob is not None:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open('wb' if args.force else 'xb') as f:f.write(blob)
    if args.report:_write_json(args.report,report,force=args.force)
    print(json.dumps({'out':str(args.out.resolve()) if blob else None,'validity':report['validity'],'bytes':len(blob) if blob else None,'optimality':report.get('optimality'),'seconds':report['timing_seconds']['end_to_end']}))
    return 0 if blob else 3
