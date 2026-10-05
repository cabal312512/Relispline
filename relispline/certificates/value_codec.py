"""Native FPZIP control for unchanged ragged values; self-contained metadata."""
import io,copy
import numpy as np
import fpzip
from .codec import compact,decode_file,wrap,uvar,readvar,unwrap,dense

def encode_values(d,o,per_curve=False):
 # Compress a zero-valued compact coordinate skeleton: this retains the real
 # clock, indices, masks and metadata, without an external original dictionary.
 skeleton=copy.deepcopy(o)
 for c in skeleton['curves']:c['y']=[0.]*len(c['y'])
 meta=wrap(compact(d,skeleton),'zstd');b=bytearray(b'RRP1' if per_curve else b'RRF1')
 b+=uvar(len(meta))+meta
 arrays=[c['y'] for c in o['curves']] if per_curve else [[v for c in o['curves'] for v in c['y']]]
 for row in arrays:
  values=fpzip.compress(np.asarray([row],dtype='<f8',order='C'),precision=0,order='C')
  b+=uvar(len(values))+values
 return bytes(b)

def decode_values(raw):
 s=io.BytesIO(raw);magic=s.read(4)
 if magic not in (b'RRF1',b'RRP1'):raise ValueError('magic')
 length=readvar(s);assert length<=64*1024**2;meta=s.read(length);assert len(meta)==length
 o=decode_file(meta);curves=o['curves'];rows=[]
 for _ in range(len(curves) if magic==b'RRP1' else 1):
  length=readvar(s);assert length<=64*1024**2;payload=s.read(length);assert len(payload)==length
  rows.append(np.asarray(fpzip.decompress(payload,order='C')).ravel().tolist())
 assert not s.read(1)
 if magic==b'RRF1':
  assert len(rows[0])==sum(len(c['indices']) for c in curves);position=0
  for c in curves:
   size=len(c['indices']);c['y']=rows[0][position:position+size];position+=size
 else:
  for c,row in zip(curves,rows):assert len(row)==len(c['indices']);c['y']=row
 return o
