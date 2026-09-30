"""Finite-budget selection of actually encoded and independently audited files."""
import time
from .bytes import simplify_bytes
from .byte_audit import audit_bytes
from .byte_codec import encode_bytes,decode_bytes,wrap_zlib,unwrap_zlib,LAYOUTS
from .many_codec import encode_many
from .many_input import validate_many,output_curves
from .many_search import solve_many

def compress_bytes(x,series,*,epsilon,relations='all',names=None,time_limit=5,mode='fast',method='best_response',transport='zlib',layout='auto'):
    """Return (file_bytes, report); best of measured candidates, not global codec optimum.

    This product budget includes candidate construction, encoding, transport and
    decoded audits. Cooperative limits may have one bounded operation overshoot;
    the benchmark/distribution supervisor supplies the 180-second process cap.
    """
    import math,numbers
    if isinstance(time_limit,bool) or not isinstance(time_limit,numbers.Real) or not math.isfinite(time_limit) or time_limit<0:raise ValueError('finite nonnegative time_limit required')
    if transport not in ('none','zlib') or layout not in ('auto',*LAYOUTS):raise ValueError('invalid transport/layout')
    started=time.perf_counter();deadline=started+time_limit
    x,ys,eps,pairs,names=validate_many(x,series,epsilon,relations,names);n=len(x)
    original={'x':x,'series':ys,'names':names};meta={'names':list(names),'epsilon':list(eps),'protected_relations':[list(v) for v in pairs],'input_samples_per_curve':n}
    full={**meta,'curves':output_curves(x,ys,[range(n) for _ in ys],names),'representation':'common_original','optimal':False,'optimality':'unknown','total_vertices':n*len(ys)}
    candidates=[];winner=None;blob_winner=None;first_compressed=None;solver_result=None
    def consider(tag,result):
        nonlocal winner,blob_winner,first_compressed
        common=all(c['indices']==result['curves'][0]['indices'] for c in result['curves'])
        encoders=[(k,lambda k=k:encode_bytes(result,k)) for k in LAYOUTS if (k!='common_fixed' or common) and (layout=='auto' or layout==k)]
        if layout=='auto':
            encoders.extend([('CG04_independent',lambda:encode_many({**result,'representation':'independent_original'}))])
            if common:encoders.append(('CG04_common',lambda:encode_many({**result,'representation':'common_original'})))
        for name,encode in encoders:
            if winner is not None and time.perf_counter()>=deadline:return
            then=time.perf_counter();raw=encode();data=wrap_zlib(raw) if transport=='zlib' else raw;encoded_at=time.perf_counter()
            decoded=decode_bytes(unwrap_zlib(data) if transport=='zlib' else data);decoded_at=time.perf_counter()
            audit=audit_bytes(original,decoded,epsilon=eps,relations=pairs,deadline=deadline)
            row={'candidate':tag,'layout':name,'raw_bytes':len(raw),'file_bytes':len(data),'transport':transport,'validity':audit['validity'],
                 'seconds':{'encode_transport':encoded_at-then,'decode_transport':decoded_at-encoded_at,'audit':time.perf_counter()-decoded_at}}
            candidates.append(row)
            if audit['valid'] and (winner is None or len(data)<len(blob_winner)):
                winner={**row,'result':result,'audit':audit};blob_winner=data
                if tag!='original' and first_compressed is None:first_compressed=time.perf_counter()-started
    consider('original',full)
    remaining=deadline-time.perf_counter()
    if remaining>0:
        solver_result=simplify_bytes(x,ys,epsilon=eps,relations=pairs,names=names,mode=mode,method=method,time_limit=remaining*.65)
        if solver_result['audit_status']=='valid':consider(method if mode=='research' else 'fast',solver_result)
    remaining=deadline-time.perf_counter()
    if remaining>0 and mode=='research':
        raw=solve_many(x,ys,eps,names=names,relations=pairs,representation='common_original',method='common_exact',time_limit=remaining*.5)
        common={**meta,'curves':output_curves(x,ys,raw['indices'],names),'representation':'common_original','optimal':False,'optimality':'not_certified_for_bytes',
                'total_vertices':sum(map(len,raw['indices'])),'common_vertex_optimal':raw['optimal']}
        consider('common04',common)
    if winner is None:
        # Never label an unfinished independent audit as completed.
        return None,{'objective':'bytes','status':'unknown','validity':'unknown','reason':'no_decoded_audit_completed','candidates':candidates,'timing_seconds':{'end_to_end':time.perf_counter()-started}}
    r=winner['result'];union=len(set().union(*(set(c['indices']) for c in r['curves'])))
    report={'objective':'bytes','status':'complete','validity':'valid','optimal':False,'optimality':'best_of_computed_and_audited_candidates',
            'selection_scope':'finite candidate/layout/transport set; no global compressed-file certificate','selected':{k:v for k,v in winner.items() if k!='result'},
            'curves':r['curves'],**meta,'total_vertices':sum(len(c['indices']) for c in r['curves']),'per_curve_vertices':[len(c['indices']) for c in r['curves']],
            'union_timestamps':union,'file_bytes':len(blob_winner),'solver_result':solver_result,'candidates':candidates,
            'timing_seconds':{'first_nonoriginal_selection':first_compressed,'end_to_end':time.perf_counter()-started}}
    return blob_winner,report
