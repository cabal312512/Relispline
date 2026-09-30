"""CG05 fixed-width headers and three coordinate-preserving layouts."""
import math,struct,zlib
from .many_input import validate_many
from .many_codec import decode_many as decode_cg04
MAGIC=b'CG05';HEAD=struct.Struct('<4sBBHIII');ROW=struct.Struct('<IdB')
LAYOUTS=('common_fixed','independent_fixed','shared_events_fixed');MAX_BYTES=64*1024**2
TRANSPORT=struct.Struct('<4sI');ZLIB_LEVEL=9

def metadata(result):
    curves=result['curves'];p=len(curves);n=result.get('input_samples_per_curve',result.get('original_n'))
    if type(n) is not int or not 2<=n<2**32:raise ValueError('original n required')
    _,_,eps,pairs,names=validate_many([0,1],[[0,0]]*p,result['epsilon'],result['protected_relations'],result.get('names'))
    encoded=[name.encode('utf-8') for name in names]
    mask=sum(1<<(a*8+b) for a,b in pairs)
    meta=struct.pack('<Q',mask)+struct.pack('<'+'d'*p,*eps)+b''.join(struct.pack('<H',len(v))+v for v in encoded)
    return n,p,meta,names

def header_bytes(result):
    _,p,meta,_=metadata(result);return HEAD.size+4*p+len(meta)

def encode_bytes(result,layout='shared_events_fixed'):
    if layout not in LAYOUTS:raise ValueError('unknown CG05 layout')
    n,p,meta,names=metadata(result);curves=result['curves'];counts=[];events={}
    for c,curve in enumerate(curves):
        ids=curve['indices'];xx=curve['x'];yy=curve['y'];m=len(ids);counts.append(m)
        if m<2 or len(xx)!=m or len(yy)!=m or ids[0]!=0 or ids[-1]!=n-1:raise ValueError('missing endpoint or coordinate')
        if any(type(i) is not int or not 0<=i<n for i in ids) or any(a>=b for a,b in zip(ids,ids[1:])):raise ValueError('bad indices')
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in [*xx,*yy]) or any(a>=b for a,b in zip(xx,xx[1:])):raise ValueError('bad coordinates')
        for i,x,y in zip(ids,xx,yy):
            if i not in events:events[i]=[x,{}]
            if struct.pack('<d',events[i][0])!=struct.pack('<d',x):raise ValueError('inconsistent shared timestamp bits')
            events[i][1][c]=y
    union=sorted(events)
    if any(events[a][0]>=events[b][0] for a,b in zip(union,union[1:])):raise ValueError('inconsistent global time order')
    if layout=='common_fixed' and any(c['indices']!=curves[0]['indices'] for c in curves):raise ValueError('common layout requires common grid')
    out=bytearray(HEAD.pack(MAGIC,LAYOUTS.index(layout),p,0,n,len(union),len(meta)))
    out.extend(struct.pack('<'+'I'*p,*counts));out.extend(meta)
    if layout=='shared_events_fixed':
        for i in union:
            x,values=events[i];out.extend(ROW.pack(i,x,sum(1<<c for c in values)))
            for c in range(p):
                if c in values:out.extend(struct.pack('<d',values[c]))
    elif layout=='common_fixed':
        for k,i in enumerate(curves[0]['indices']):out.extend(struct.pack('<Id'+'d'*p,i,curves[0]['x'][k],*(c['y'][k] for c in curves)))
    else:
        for c in curves:
            for i,x,y in zip(c['indices'],c['x'],c['y']):out.extend(struct.pack('<Idd',i,x,y))
    if len(out)>MAX_BYTES:raise ValueError('CG05 length limit')
    return bytes(out)

def decode_bytes(blob):
    if not isinstance(blob,(bytes,bytearray)) or not 4<=len(blob)<=MAX_BYTES:raise ValueError('invalid binary length')
    if blob[:4]==b'CG04':return decode_cg04(blob)
    if len(blob)<HEAD.size:raise ValueError('truncated header')
    magic,mode,p,flags,n,u,mlen=HEAD.unpack_from(blob)
    if magic!=MAGIC or mode>=len(LAYOUTS) or flags or not 2<=p<=8 or n<2 or not 2<=u<=n:raise ValueError('invalid CG05 header')
    off=HEAD.size
    if len(blob)<off+4*p:raise ValueError('truncated counts')
    counts=struct.unpack_from('<'+'I'*p,blob,off);off+=4*p
    if any(not 2<=v<=u for v in counts) or mlen<8+10*p or mlen>8+522*p or off+mlen>len(blob):raise ValueError('invalid count/metadata length')
    payload=(12+8*p)*u if mode==0 else 20*sum(counts) if mode==1 else 13*u+8*sum(counts)
    if len(blob)!=off+mlen+payload or (mode==0 and any(v!=u for v in counts)):raise ValueError('payload length mismatch')
    end=off+mlen;mask,=struct.unpack_from('<Q',blob,off);off+=8
    validmask=sum(1<<(a*8+b) for a in range(p) for b in range(a+1,p))
    if mask&~validmask:raise ValueError('invalid relation mask')
    pairs=[[a,b] for a in range(p) for b in range(a+1,p) if mask&(1<<(a*8+b))]
    eps=list(struct.unpack_from('<'+'d'*p,blob,off));off+=8*p;names=[]
    try:
        for _ in range(p):
            if off+2>end:raise ValueError('truncated name')
            length,=struct.unpack_from('<H',blob,off);off+=2
            if not 1<=length<=512 or off+length>end:raise ValueError('invalid name length')
            names.append(blob[off:off+length].decode('utf-8'));off+=length
    except UnicodeError as e:raise ValueError('invalid name') from e
    if off!=end:raise ValueError('extra metadata')
    validate_many([0,1],[[0,0]]*p,eps,pairs,names)
    curves=[{'name':name,'indices':[],'x':[],'y':[]} for name in names]
    def add(c,i,x,y):
        r=curves[c];r['indices'].append(i);r['x'].append(x);r['y'].append(y)
    if mode==2:
        prev=-1;prevx=-math.inf
        for _ in range(u):
            if off+ROW.size>len(blob):raise ValueError('truncated event')
            i,x,cm=ROW.unpack_from(blob,off);off+=ROW.size
            if not prev<i<n or not math.isfinite(x) or not prevx<x or not 0<cm<1<<p:raise ValueError('invalid event')
            prev,prevx=i,x
            for c in range(p):
                if cm&(1<<c):
                    if off+8>len(blob):raise ValueError('truncated value')
                    y,=struct.unpack_from('<d',blob,off);off+=8;add(c,i,x,y)
    elif mode==0:
        row=struct.Struct('<Id'+'d'*p)
        for _ in range(u):
            data=row.unpack_from(blob,off);off+=row.size
            for c in range(p):add(c,data[0],data[1],data[2+c])
    else:
        for c,m in enumerate(counts):
            for _ in range(m):
                i,x,y=struct.unpack_from('<Idd',blob,off);off+=20;add(c,i,x,y)
    if off!=len(blob) or any(len(c['indices'])!=m for c,m in zip(curves,counts)):raise ValueError('inconsistent counts')
    r={'schema_version':5,'layout':LAYOUTS[mode],'representation':'common_original' if mode==0 else 'independent_original','original_n':n,'input_samples_per_curve':n,'names':names,'epsilon':eps,'protected_relations':pairs,'curves':curves,'optimality':'not_carried_by_binary','validity':'requires_original_audit'}
    # Finite, ordered, endpoint and cross-curve consistency checks; memory is
    # bounded by already-validated file length, never by the declared original n.
    if encode_bytes(r,LAYOUTS[mode])!=bytes(blob):raise ValueError('noncanonical encoding')
    return r

def wrap_zlib(blob):
    if len(blob)>MAX_BYTES:raise ValueError('transport input limit')
    return TRANSPORT.pack(b'CGZ1',len(blob))+zlib.compress(blob,level=ZLIB_LEVEL)

def unwrap_zlib(blob):
    if len(blob)<TRANSPORT.size or len(blob)>MAX_BYTES+MAX_BYTES//100+1024:raise ValueError('invalid transport length')
    magic,n=TRANSPORT.unpack_from(blob)
    if magic!=b'CGZ1' or not 0<n<=MAX_BYTES:raise ValueError('invalid transport header')
    z=zlib.decompressobj()
    try:out=z.decompress(blob[TRANSPORT.size:],n+1)
    except zlib.error as e:raise ValueError('invalid zlib stream') from e
    if len(out)!=n or not z.eof or z.unused_data or z.unconsumed_tail:raise ValueError('invalid bounded zlib payload')
    return out
