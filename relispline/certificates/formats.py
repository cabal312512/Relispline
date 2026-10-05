"""The same paid format portfolio for full inputs and candidates."""
import hashlib,time
import numpy as np
from .codec import compact,dense,wrap,unwrap,decode
from .value_codec import encode_values,decode_values
from .audit import audit
from relispline.byte_codec import encode_bytes,decode_bytes
from relispline.many_codec import encode_many
def geometry_key(o):
 h=hashlib.sha256()
 for c in o['curves']:
  h.update(np.asarray(c['indices'],dtype='<u4').tobytes());h.update(np.asarray(c['x'],dtype='<f8').tobytes());h.update(np.asarray(c['y'],dtype='<f8').tobytes())
 return h.hexdigest()

def formats(d,o,cache=None,audit_seconds=60,total_deadline=None):
 start=time.perf_counter();cache={} if cache is None else cache;rows=[];best=None
 common=len({tuple(c['indices']) for c in o['curves']})==1
 enc=[('compact_shared',lambda:compact(d,o)),('CG05_shared',lambda:encode_bytes(o)),
      ('CG04_independent',lambda:encode_many({**o,'representation':'independent_original'}))]
 if common:enc += [('compact_common',lambda:compact(d,o,True)),('CG05_common',lambda:encode_bytes(o,'common_fixed')),
                  ('CG04_common',lambda:encode_many({**o,'representation':'common_original'}))]
 if all(len(c['indices'])==len(d['x']) for c in o['curves']):
  enc += [('dense_float64',lambda:dense(d)),('native_fpzip_lossless',lambda:dense(d,'fpzip'))]
 for layout,encoder in enc:
  if total_deadline is not None and time.perf_counter()>=total_deadline:break
  before=time.perf_counter()
  try:
   raw=encoder();coded=time.perf_counter();decoded=decode_bytes(raw) if layout.startswith('CG0') else decode(raw);decoded_at=time.perf_counter()
   key=geometry_key(decoded)
   if key not in cache:cache[key]=audit(d,decoded,metrics=False,deadline=min(time.perf_counter()+audit_seconds,total_deadline) if total_deadline is not None else time.perf_counter()+audit_seconds)
   a=cache[key];audited_at=time.perf_counter()
   for engine in ['raw','zlib','zstd']:
    if total_deadline is not None and time.perf_counter()>=total_deadline:break
    transport_start=time.perf_counter();blob=wrap(raw,engine);assert unwrap(blob)==raw
    row={'layout':layout,'transport':engine,'raw_bytes':len(raw),'file_bytes':len(blob),
     'numeric_error_valid':a['numeric_error_valid'],'strict_relations_valid':a['strict_relations_valid'],
     'original_vertex_representation':a['original_vertex_representation'],
     'seconds':{'encode':coded-before,'decode':decoded_at-coded,'audit_or_cached_geometry':audited_at-decoded_at,
                'transport_roundtrip':time.perf_counter()-transport_start}}
    rows.append(row)
    if a['numeric_error_valid'] and (total_deadline is None or time.perf_counter()<=total_deadline) and (best is None or len(blob)<len(best[0])):best=(blob,row,decoded,a)
  except Exception as exc:
   rows.append({'layout':layout,'status':'failed_or_uncompleted','error':repr(exc),'seconds':time.perf_counter()-before})
 return best,rows,time.perf_counter()-start

def fair_formats(d,o):
 start=time.perf_counter();best,entries,seconds=formats(d,o,audit_seconds=90)
 assert best and best[3]['valid'];known=geometry_key(best[2]);checks=0
 for per_curve in [False,True]:
  name='fpzip_ragged_per_curve' if per_curve else 'fpzip_ragged_packed'
  before=time.perf_counter()
  try:
   raw=encode_values(d,o,per_curve);decoded=decode_values(raw)
   assert geometry_key(decoded)==known, 'Retained coordinate bits changed'
   aa=audit(d,decoded,metrics=False,deadline=time.perf_counter()+90);assert aa['valid'];checks+=1
   for engine in ['raw','zlib','zstd']:
    blob=wrap(raw,engine);actual=decode_values(unwrap(blob));assert geometry_key(actual)==known
    row=dict(layout=name,transport=engine,raw_bytes=len(raw),file_bytes=len(blob),numeric_error_valid=True,
     strict_relations_valid=True,original_vertex_representation=True,seconds_since_layout_start=time.perf_counter()-before)
    entries.append(row)
    if len(blob)<len(best[0]):best=blob,row,actual,aa
  except Exception as exc:entries.append(dict(layout=name,status='failed_or_invalid',error=repr(exc),seconds=time.perf_counter()-before))
 return best,entries,dict(seconds=time.perf_counter()-start,new_geometry_audits=checks,
  scope='Equal codec options for original and retained outputs; compressed zero-value coordinate skeleton plus native FPZIP retained values')
