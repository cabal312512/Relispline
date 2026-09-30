"""Preserved scalar EDF/WFDB decoders for independent source tests."""
from fractions import Fraction as F
import math,re,struct

def edf_header(raw):
    if len(raw)<256:raise ValueError('Truncated EDF header')
    ns=int(raw[252:256]);header_bytes=int(raw[184:192])
    if header_bytes!=256+256*ns or len(raw)<header_bytes:raise ValueError('EDF header layout')
    if raw[192:236].strip().startswith(b'EDF+D'):raise ValueError('Discontinuous EDF not supported')
    duration=F(raw[244:252].decode().strip());records=int(raw[236:244])
    fields={};offset=256
    for name,width in [('label',16),('transducer',80),('units',8),('physical_min',8),('physical_max',8),('digital_min',8),('digital_max',8),('prefilter',80),('samples',8),('reserved',32)]:
        fields[name]=[raw[offset+i*width:offset+(i+1)*width].decode('ascii').strip() for i in range(ns)];offset+=ns*width
    return header_bytes,ns,duration,records,fields

def decode_edf(raw,count):
    size,ns,duration,records,fields=edf_header(raw)
    labels=[v.replace('.','').lower() for v in fields['label']]
    ids=[labels.index('c3'),labels.index('c4')]
    samples=[int(v) for v in fields['samples']]
    if samples[ids[0]]!=samples[ids[1]]:raise ValueError('Unequal channel rates')
    if fields['units'][ids[0]]!=fields['units'][ids[1]] or fields['units'][ids[0]].lower() not in ('uv','µv'):raise ValueError('Expected matching microvolt units')
    rate=F(samples[ids[0]])/duration;needed=math.ceil(count/samples[ids[0]])
    if records<needed or len(raw)<size+needed*sum(samples)*2:raise ValueError('Truncated EDF data')
    channels=[]
    for idx in ids:
        dmin,dmax=F(fields['digital_min'][idx]),F(fields['digital_max'][idx])
        pmin,pmax=F(fields['physical_min'][idx]),F(fields['physical_max'][idx])
        if dmin>=dmax or pmin>=pmax:raise ValueError('Invalid EDF calibration')
        values=[]
        for rec in range(needed):
            offset=size+(rec*sum(samples)+sum(samples[:idx]))*2
            digital=struct.unpack_from('<'+'h'*samples[idx],raw,offset)
            # Original acquisition filtering is disclosed by the header; none added.
            values.extend(float(pmin+F(v-dmin)*(pmax-pmin)/(dmax-dmin)) for v in digital)
        channels.append(values[:count])
    meta={'format':'EDF+ continuous','channel_indices':ids,'labels':[fields['label'][i] for i in ids],
          'units':[fields['units'][i] for i in ids],'sampling_hz_exact':str(rate),'decoded_samples':count,
          'transport_record_samples':needed*samples[ids[0]],'all_channel_header':fields,
          'time_origin':'first stored sample = 0 seconds; calendar fields not needed',
          'transform':'digital to physical via exact Fraction header endpoints, then rounded binary64; x=float(Fraction(index)/rate); no added filters'}
    return {'x':[float(F(k)/rate) for k in range(count)],'a':channels[0],'b':channels[1]},meta

def decode_212(header,raw,count):
    lines=[s for s in header.decode('ascii').splitlines() if s and not s.startswith('#')]
    top=lines[0].split();assert int(top[1])==2
    rate=F(top[2]);total=int(top[3]); assert total>=count
    defs=[line.split() for line in lines[1:3]]
    if any(d[1]!='212' for d in defs) or defs[0][0]!=defs[1][0]:raise ValueError('Expected single-file two-channel WFDB212')
    if len(raw)!=count*3:raise ValueError('212 prefix length')
    channels=[[],[]]
    for k in range(count):
        lo,packed,hi=raw[3*k:3*k+3]
        for c,v in enumerate((lo+((packed&15)<<8),hi+((packed>>4)<<8))):
            if v>=2048:v-=4096
            if v==-2048:raise ValueError('WFDB missing-sample sentinel')
            channels[c].append(v)
    calibration=[]
    for c,d in enumerate(defs):
        m=re.fullmatch(r'([^(/]+)(?:\(([-+0-9]+)\))?(?:/(\S+))?',d[2])
        if not m:raise ValueError('Gain syntax')
        gain=F(m[1]);baseline=int(m[2]) if m[2] else int(d[4]);unit=m[3] or 'mV'
        if gain<=0 or unit!='mV':raise ValueError('Expected positive gain in mV')
        if channels[c][0]!=int(d[5]):raise ValueError('Initial sample disagrees with independent header value')
        calibration.append({'gain_exact':str(gain),'baseline':baseline,'unit':unit,'initial_digital':channels[c][0]})
        channels[c]=[float(F(v-baseline)/gain) for v in channels[c]]
    meta={'format':'WFDB212','labels':[d[-1] for d in defs],'units':['mV','mV'],'sampling_hz_exact':str(rate),
          'decoded_samples':count,'calibration':calibration,'transform':'(digital-baseline)/gain using exact Fraction then rounded binary64; x=index/header_hz; no added filters',
          'time_origin':'first stored sample = 0 seconds','header_initial_samples_verified':True}
    return {'x':[float(F(k)/rate) for k in range(count)],'a':channels[0],'b':channels[1]},meta
