from fractions import Fraction as F
import importlib.util
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('phase3_fetch',ROOT/'research/decoders.py')
fetch=importlib.util.module_from_spec(spec);spec.loader.exec_module(fetch)

def test_known_wfdb212_signed_patterns_and_calibration():
    pairs=[(-2047,2047),(-1,0),(1,-2),(1000,-1000)]
    raw=bytearray()
    for a,b in pairs:
        a&=4095;b&=4095;raw.extend([a&255,((a>>8)&15)|((b>>8)<<4),b&255])
    header=b'x 2 360 4\nx.dat 212 200 12 0 -2047 0 0 lead1\nx.dat 212 200 12 0 2047 0 0 lead2\n'
    data,_=fetch.decode_212(header,bytes(raw),4)
    assert data['a']==[float(F(a,200)) for a,b in pairs]
    assert data['b']==[float(F(b,200)) for a,b in pairs]

def test_development_edf_decode_matches_scalar_header_formula():
    path=ROOT/'tests/fixtures/eeg-development.edf'
    raw=path.read_bytes();data,meta=fetch.decode_edf(raw,256)
    size,ns,duration,records,fields=fetch.edf_header(raw)
    for key,idx in zip(['a','b'],meta['channel_indices']):
        count=list(map(int,fields['samples']));offset=size+2*sum(count[:idx])
        v=int.from_bytes(raw[offset:offset+2],byteorder='little',signed=True)
        p0,p1=map(F,[fields['physical_min'][idx],fields['physical_max'][idx]])
        d0,d1=map(F,[fields['digital_min'][idx],fields['digital_max'][idx]])
        assert data[key][0]==float((F(v)-d0)/(d1-d0)*(p1-p0)+p0)
    assert meta['decoded_samples']==256 and all(v>=0 for v in data['x'])
