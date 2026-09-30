"""Byte comparison rendered inside the existing compact many-curve viewer."""
import base64,time
from .bytes import simplify_bytes
from .byte_codec import encode_bytes,decode_bytes,header_bytes
from .byte_audit import audit_bytes
from .many_search import solve_many
from .many_input import validate_many,output_curves

def compute_byte_view(data,epsilon):
    from .many_view import chart
    x,ys,eps,pairs,names=validate_many(data['x'],data['series'],epsilon,names=data.get('names'))
    started=time.perf_counter();s=solve_many(x,ys,eps,names=names,relations=pairs,time_limit=3,max_nodes=2000)
    point={'curves':output_curves(x,ys,s['indices'],names),'names':list(names),'input_samples_per_curve':len(x),'epsilon':list(eps),'protected_relations':[list(v) for v in pairs],
           'representation':'independent_original','objective':'vertices','total_vertices':sum(map(len,s['indices'])),'union_timestamps':len(set().union(*map(set,s['indices']))),
           'optimal':s['optimal'],'lower_bound':s['lower_bound'],'upper_bound':s['upper_bound'],'bound_units':'total_vertices','timing_seconds':{'end_to_end':time.perf_counter()-started},'protects_all_pairs':True}
    result=simplify_bytes(x,ys,epsilon=eps,names=names,relations=pairs,mode='research',method='best_response',time_limit=5)
    result['protects_all_pairs']=True
    def view(r):
        then=time.perf_counter();blob=encode_bytes(r);decoded=decode_bytes(blob);a=audit_bytes(data,decoded,epsilon=eps,deadline=time.perf_counter()+10)
        if not a['valid']:raise RuntimeError('viewer byte decode audit did not complete')
        r['audit']=a;r['timing_seconds']['decoded_audit_and_codec']=time.perf_counter()-then
        return {'result':r,'binary':{'total_bytes':len(blob),'metadata_bytes':header_bytes(r),'data_bytes':len(blob)-header_bytes(r),'layout':'shared_events_fixed'},'encoded':base64.b64encode(blob).decode(),'extension':'cg05','svg':chart(data,r)}
    return {'objective':'bytes','input':data,'common':view(point),'independent':view(result),'witness':None}
