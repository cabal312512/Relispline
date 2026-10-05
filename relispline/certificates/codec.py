"""One compact original-coordinate layout and self-contained dense baselines.

No new optimality claims. Variable-length gaps make costs context dependent.
"""
import io,json,struct,zlib,math
import numpy as np
import fpzip,zstandard as zs
from .common import output,pairs
def uvar(v):
 if type(v) is not int or v<0:raise ValueError('unsigned integer required')
 b=bytearray()
 while v>=128:b.append((v&127)|128);v>>=7
 b.append(v);return bytes(b)
def readvar(s):
 value=0
 for shift in range(0,70,7):
  b=s.read(1)
  if not b:raise ValueError('truncated varint')
  value|=(b[0]&127)<<shift
  if not b[0]&128:return value
 raise ValueError('oversized varint')
def clock(d):
 x=np.asarray(d['x'],dtype='<f8');start=float(x[0]);step=float(x[1])-start
 generated=np.array([start+i*step for i in range(len(x))],dtype='<f8')
 regular=generated.tobytes()==x.tobytes()
 return regular,start,step
def header(d,magic):
 regular,start,step=clock(d);p=len(d['series']);n=len(d['x']);names=d.get('names',[f'C{i+1}' for i in range(p)])
 b=bytearray(magic+bytes([p,int(regular)])+uvar(n));r=pairs(d)
 b+=struct.pack('<I',sum(1<<(a*p+b) for a,b in r)) if p<=5 else struct.pack('<Q',sum(1<<(a*p+b) for a,b in r))
 for name,e in zip(names,d['epsilon']):
  t=name.encode();b+=uvar(len(t))+t+struct.pack('<d',e)
 if regular:b+=struct.pack('<dd',start,step)
 return b,regular
def compact(d,o,common=False):
 b,regular=header(d,b'RLC1' if not common else b'RLM1')
 curves=o['curves'];maps=[dict(zip(c['indices'],zip(c['x'],c['y']))) for c in curves]
 union=sorted(set().union(*maps));b+=uvar(len(union));previous=0
 if common and any(set(m)!=set(union) for m in maps):raise ValueError('common indices required')
 for i in union:
  b+=uvar(i-previous);previous=i
  if not regular:b+=struct.pack('<d',next(m[i][0] for m in maps if i in m))
  mask=sum(1<<c for c,m in enumerate(maps) if i in m)
  if not common:b.append(mask)
  for m in maps:
   if i in m:b+=struct.pack('<d',m[i][1])
 return bytes(b)
def dense(d,engine='raw',values=None):
 a=np.asarray(d['series'] if values is None else values,dtype='<f8',order='C');b,regular=header(d,{'raw':b'RLD1','fpzip':b'RLF1','zfp':b'RLZ1'}[engine])
 if not regular:b+=np.asarray(d['x'],dtype='<f8').tobytes()
 if engine=='fpzip':b+=fpzip.compress(a,precision=0,order='C')
 elif engine=='zfp':
  import zfpy
  b+=zfpy.compress_numpy(a,tolerance=min(d['epsilon']),write_header=True)
 else:b+=a.tobytes()
 return bytes(b)
def wrap(raw,engine):
 if engine=='raw':return b'RLT1\x00'+raw
 if engine=='zlib':return b'RLT1\x01'+zlib.compress(raw,9)
 if engine=='zstd':return b'RLT1\x02'+zs.ZstdCompressor(level=9,threads=0).compress(raw)
 raise ValueError(engine)
def unwrap(blob):
 if len(blob)<5 or blob[:4]!=b'RLT1':raise ValueError('magic')
 mode=blob[4];payload=blob[5:]
 limit=64*1024**2
 if mode==0:
  if len(payload)>limit:raise ValueError('file size')
  return payload
 if mode==1:
  dec=zlib.decompressobj();out=dec.decompress(payload,limit+1)
  if len(out)>limit or dec.unconsumed_tail or not dec.eof or dec.unused_data:raise ValueError('transport size/truncation/trailing')
  return out
 if mode==2:
  size=zs.frame_content_size(payload)
  if size>limit:raise ValueError('transport size')
  return zs.ZstdDecompressor().decompress(payload,max_output_size=limit,allow_extra_data=False)
 raise ValueError('transport')
def decode(raw):
 if len(raw)>64*1024**2:raise ValueError('file size')
 s=io.BytesIO(raw);magic=s.read(4)
 if magic not in (b'RLC1',b'RLM1',b'RLD1',b'RLF1',b'RLZ1'):raise ValueError('format')
 p,regular=s.read(2);n=readvar(s);mask=struct.unpack('<I' if p<=5 else '<Q',s.read(4 if p<=5 else 8))[0]
 if not 2<=p<=8 or regular not in (0,1) or not 2<=n<=1000000:raise ValueError('dimensions')
 allowed=sum(1<<(a*p+b) for a in range(p) for b in range(a+1,p))
 if mask&~allowed:raise ValueError('relation mask')
 names=[];eps=[]
 for _ in range(p):
  length=readvar(s)
  if length>4096:raise ValueError('name size')
  text=s.read(length)
  if len(text)!=length:raise ValueError('truncated name')
  names.append(text.decode());eps.append(struct.unpack('<d',s.read(8))[0])
 if len(set(names))!=p or not all(math.isfinite(e) and e>=0 for e in eps):raise ValueError('metadata')
 start=step=None
 if regular:
  start,step=struct.unpack('<dd',s.read(16))
  if not math.isfinite(start) or not math.isfinite(step) or step<=0:raise ValueError('clock')
 r=[(a,b) for a in range(p) for b in range(a+1,p) if mask>>(a*p+b)&1]
 if magic in (b'RLD1',b'RLF1',b'RLZ1'):
  x=[start+i*step for i in range(n)] if regular else np.frombuffer(s.read(8*n),dtype='<f8').tolist()
  rest=s.read()
  if magic==b'RLF1':a=np.asarray(fpzip.decompress(rest,order='C')).reshape(p,n)
  elif magic==b'RLZ1':
   import zfpy
   a=zfpy.decompress_numpy(rest).reshape(p,n)
  else:a=np.frombuffer(rest,dtype='<f8').reshape(p,n)
  d={'x':x,'series':a.tolist(),'names':names,'epsilon':eps,'relations':r}
  return output(d,[range(n)]*p)
 count=readvar(s)
 if not 2<=count<=n:raise ValueError('union size')
 cs=[{'name':name,'indices':[],'x':[],'y':[]} for name in names];i=0;previous=-1
 for _ in range(count):
  i+=readvar(s);t=start+i*step if regular else struct.unpack('<d',s.read(8))[0]
  present=s.read(1)[0] if magic==b'RLC1' else (1<<p)-1
  if not present or present>>p or i>=n or i<=previous:raise ValueError('index/mask')
  previous=i
  for c in range(p):
   if present>>c&1:cs[c]['indices'].append(i);cs[c]['x'].append(t);cs[c]['y'].append(struct.unpack('<d',s.read(8))[0])
 if s.read(1):raise ValueError('trailing bytes')
 if any(len(c['indices'])<2 or c['indices'][0]!=0 or c['indices'][-1]!=n-1 for c in cs):raise ValueError('missing endpoints')
 return {'input_samples_per_curve':n,'names':names,'epsilon':eps,'protected_relations':r,'curves':cs}

def decode_file(blob):
 """Read a delivered RLT1 file, including its historical-format payloads."""
 from relispline.byte_codec import decode_bytes,unwrap_zlib
 raw=unwrap_zlib(blob) if blob[:4]==b'CGZ1' else unwrap(blob)
 return decode_bytes(raw) if raw[:4] in (b'CG04',b'CG05') else decode(raw)
