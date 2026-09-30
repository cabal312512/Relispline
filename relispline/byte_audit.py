"""Independent bounded full-domain audit, without graph/search predicates.

All simplified bends are original abscissae. On every original interval both
differences are affine: matching endpoint signs plus an identical root when
signs differ is necessary and sufficient for the full sign function to agree.
"""
from bisect import bisect_right
from fractions import Fraction as Q
import struct,time
from .many_input import validate_many

class AuditDeadline(TimeoutError):pass
def check(deadline):
    if deadline is not None and time.perf_counter()>=deadline:raise AuditDeadline('audit_deadline')
def bits(v):return struct.pack('<d',float(v))
def sign(v):return int(v>0)-int(v<0)

def audit_bytes(original,simplified,*,epsilon,relations='all',deadline=None):
    start=time.perf_counter()
    try:
        x,ys,eps,pairs,names=validate_many(original['x'],original['series'],epsilon,relations,original.get('names'))
        curves=simplified['curves'] if isinstance(simplified,dict) else simplified
        if not isinstance(curves,(tuple,list)) or len(curves)!=len(ys):raise ValueError('one output per original curve required')
        n=len(x);ids=[]
        for c,(y,out) in enumerate(zip(ys,curves)):
            check(deadline);idx=out['indices']
            if not isinstance(idx,(list,tuple)) or len(idx)<2 or any(type(i) is not int or not 0<=i<n for i in idx) or idx[0]!=0 or idx[-1]!=n-1 or any(a>=b for a,b in zip(idx,idx[1:])):raise ValueError('invalid original indices')
            if len(out['x'])!=len(idx) or len(out['y'])!=len(idx):raise ValueError('coordinate length')
            for k,i in enumerate(idx):
                if k%64==0:check(deadline)
                if bits(out['x'][k])!=bits(x[i]) or bits(out['y'][k])!=bits(y[i]):
                    return {'valid':False,'validity':'invalid','witness':{'kind':'source_bits','curve':c,'index':i}}
            ids.append(idx)
        # Identity proof still checks every retained coordinate bit above.
        if all(len(i)==n for i in ids):
            return {'valid':True,'validity':'valid','proof':'identity_after_bitwise_source_check','seconds':time.perf_counter()-start}
        qx=[Q(float(t)) for t in x];old=[];values=[];errors=[]
        for c,(y,idx,tol) in enumerate(zip(ys,ids,eps)):
            qy=[Q(float(v)) for v in y];old.append(qy);vv=[];seg=0;worst=Q(0)
            for i,t in enumerate(qx):
                if i%64==0:check(deadline)
                while seg+1<len(idx)-1 and idx[seg+1]<i:seg+=1
                a,b=idx[seg:seg+2]
                v=qy[i] if i==a or i==b else qy[a]+(qy[b]-qy[a])*(t-qx[a])/(qx[b]-qx[a])
                vv.append(v);err=abs(v-qy[i]);worst=max(worst,err)
                if err>Q(tol):return {'valid':False,'validity':'invalid','witness':{'kind':'error','curve':c,'index':i,'error_exact':str(err)}}
            values.append(vv);errors.append(str(worst))
        crossings=0;overlap_intervals=0
        for a,b in pairs:
            for i in range(n-1):
                if i%64==0:check(deadline)
                u=old[a][i]-old[b][i];v=old[a][i+1]-old[b][i+1]
                s=values[a][i]-values[b][i];t=values[a][i+1]-values[b][i+1]
                same=sign(u)==sign(s) and sign(v)==sign(t)
                if u*v<0:
                    crossings+=1;same=same and u*(t-s)==s*(v-u)
                if u==v==0:overlap_intervals+=1
                if not same:return {'valid':False,'validity':'invalid','witness':{'kind':'relation','curves':[a,b],'interval':[i,i+1]}}
        return {'valid':True,'validity':'valid','max_errors_exact':errors,'crossing_intervals':crossings,'overlap_intervals':overlap_intervals,
                'source_bits_preserved':True,'seconds':time.perf_counter()-start,'proof':'exact affine interval signs and roots'}
    except AuditDeadline:
        return {'valid':None,'validity':'unknown','reason':'audit_deadline','seconds':time.perf_counter()-start}
