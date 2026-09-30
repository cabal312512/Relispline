"""CG04 little-endian binary: independently decodable coordinates, no log inside.

Header <4sBBI: magic, layout(0 common/1 independent), curve count, JSON bytes.
Canonical UTF-8 metadata: names, epsilon, protected_relations, per-curve counts.
Common payload: m*(uint32 original_index + float64 x), then p*m float64 y.
Independent payload: for each curve, m*(uint32 index + float64 x + float64 y).
All arrays are contiguous by field. Full original input is still needed to audit.
"""
import json,math,struct
from .many_input import validate_many
MAGIC=b'CG04';HEADER=struct.Struct('<4sBBI');MAX_BYTES=64*1024**2

def encode_many(result):
    curves=result['curves'];p=len(curves)
    if not 2<=p<=8:raise ValueError('requires 2..8 curves')
    common=result.get('representation')=='common_original'
    if common and any(c['indices']!=curves[0]['indices'] or c['x']!=curves[0]['x'] for c in curves):raise ValueError('common layout requires identical grids')
    counts=[]
    for c in curves:
        n=len(c['x']);counts.append(n)
        if n<2 or len(c['y'])!=n or len(c['indices'])!=n:raise ValueError('invalid curve lengths')
        if any(isinstance(i,bool) or not isinstance(i,int) or not 0<=i<2**32 for i in c['indices']) or any(b<=a for a,b in zip(c['indices'],c['indices'][1:])):raise ValueError('invalid indices')
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in c['x']+c['y']) or any(b<=a for a,b in zip(c['x'],c['x'][1:])):raise ValueError('invalid coordinates')
    names=result.get('names',[c.get('name',f'C{i+1}') for i,c in enumerate(curves)])
    eps=result['epsilon'];pairs=result['protected_relations']
    # Validate metadata with a small common dummy domain, not by trusting claims.
    _,_,eps,pairs,names=validate_many([0,1],[[0,0]]*p,eps,pairs,names)
    meta=json.dumps({'names':list(names),'epsilon':list(eps),'protected_relations':[list(t) for t in pairs],'counts':counts},ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    parts=[HEADER.pack(MAGIC,0 if common else 1,p,len(meta)),meta]
    def put(fmt,values):parts.append(struct.pack('<'+str(len(values))+fmt,*values))
    if common:
        put('I',curves[0]['indices']);put('d',curves[0]['x'])
        for c in curves:put('d',c['y'])
    else:
        for c in curves:put('I',c['indices']);put('d',c['x']);put('d',c['y'])
    blob=b''.join(parts)
    if len(blob)>MAX_BYTES:raise ValueError('encoded data exceeds 64 MiB')
    return blob

def decode_many(blob):
    if not isinstance(blob,(bytes,bytearray)) or not HEADER.size<=len(blob)<=MAX_BYTES:raise ValueError('invalid CG04 length')
    magic,layout,p,length=HEADER.unpack_from(blob)
    if magic!=MAGIC or layout not in (0,1) or not 2<=p<=8 or length>len(blob)-HEADER.size:raise ValueError('unsupported binary schema')
    try:meta=json.loads(blob[HEADER.size:HEADER.size+length])
    except (ValueError,UnicodeError) as e:raise ValueError('invalid metadata') from e
    if not isinstance(meta,dict) or set(meta)!={'names','epsilon','protected_relations','counts'}:raise ValueError('invalid metadata fields')
    counts=meta['counts']
    if not isinstance(counts,list) or len(counts)!=p or any(isinstance(n,bool) or not isinstance(n,int) or n<2 for n in counts):raise ValueError('invalid vertex counts')
    if layout==0 and any(n!=counts[0] for n in counts):raise ValueError('common counts disagree')
    expected=(12*counts[0]+8*sum(counts)) if layout==0 else 20*sum(counts)
    offset=HEADER.size+length
    if len(blob)-offset!=expected:raise ValueError('payload length mismatch')
    def take(fmt,n):
        nonlocal offset
        data=list(struct.unpack_from('<'+str(n)+fmt,blob,offset));offset+=n*struct.calcsize(fmt);return data
    if layout==0:
        idx=take('I',counts[0]);x=take('d',counts[0]);curves=[{'indices':idx.copy(),'x':x.copy(),'y':take('d',n)} for n in counts]
    else:curves=[{'indices':take('I',n),'x':take('d',n),'y':take('d',n)} for n in counts]
    result={'schema_version':4,'representation':'common_original' if layout==0 else 'independent_original','names':meta['names'],'epsilon':meta['epsilon'],'protected_relations':meta['protected_relations'],'curves':curves,'optimality':'not_carried_by_binary','validity':'requires_original_audit'}
    # Re-encoding validates all structure and finite/order conditions. Canonical
    # encoding is not needed for reading, and contains no optimization certificate.
    encode_many(result)
    for c,name in zip(curves,meta['names']):c['name']=name
    return result

def binary_sizes(result,blob=None):
    blob=encode_many(result) if blob is None else blob
    _,layout,_,mlen=HEADER.unpack_from(blob)
    return {'data_bytes':len(blob)-HEADER.size-mlen,'metadata_bytes':HEADER.size+mlen,'total_bytes':len(blob),
            'audit_log_bytes':len(json.dumps(result.get('audit',{}),ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()),'layout':'common' if layout==0 else 'independent'}
