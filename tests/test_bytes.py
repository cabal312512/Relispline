import copy,itertools,random,struct,time
import pytest
from relispline import simplify_bytes
from relispline.byte_audit import audit_bytes
from relispline.many_audit import audit_many
from relispline.many_input import output_curves
from relispline.byte_codec import encode_bytes,decode_bytes,header_bytes,wrap_zlib,unwrap_zlib,LAYOUTS,HEAD

def toy():
    return {'x':list(range(9)),'series':[[0,1,2,3,4,3,2,1,0],[100,103,106,104.5,103,101.5,100,104,108],[200,203,202,201,200,199,198,197,196]],'epsilon':[2,0,0]}

def record(d,ids,names=None,pairs='all'):
    from relispline.many_input import validate_many
    x,ys,e,r,nn=validate_many(d['x'],d['series'],d['epsilon'],pairs,names)
    return {'curves':output_curves(x,ys,ids,nn),'input_samples_per_curve':len(x),'names':list(nn),'epsilon':list(e),'protected_relations':list(r)}

def test_toy_cost_and_joint_certificate():
    d=toy();r=simplify_bytes(**d,method='joint',time_limit=10,max_nodes=5000)
    assert r['file_bytes']==r['header_bytes']+153
    assert r['total_vertices']==11 and r['optimal'] and r['bound_units']=='encoded_bytes'
    v=record(d,[[0,3,8],[0,2,6,8],[0,1,8]])
    assert len(encode_bytes(v))==r['file_bytes']+5
    assert audit_many(d,r,epsilon=d['epsilon'])['valid']

@pytest.mark.parametrize('pairs',[[],[[0,1]],'all'])
def test_empty_or_disconnected_geometry_still_cost_coupled(pairs):
    r=simplify_bytes(**toy(),relations=pairs,method='joint',time_limit=10)
    assert r['optimal'] and r['file_bytes']==r['header_bytes']+153

@pytest.mark.parametrize('layout',LAYOUTS)
def test_codec_bits_metadata_and_transport(layout):
    d={'x':[-0.,1.,3.,8.],'series':[[-0.,0.,1.,0.],[1.,2.,3.,-0.]],'epsilon':[1.,2.]}
    r=record(d,[[0,1,3]]*2,['温度'*40,'β']);b=encode_bytes(r,layout);v=decode_bytes(b)
    assert encode_bytes(v,layout)==b and audit_bytes(d,v,epsilon=d['epsilon'])['valid']
    assert struct.pack('<d',v['curves'][0]['x'][0])==struct.pack('<d',-0.)
    assert unwrap_zlib(wrap_zlib(b))==b
    if layout=='shared_events_fixed':assert len(b)==header_bytes(r)+13*3+8*6

def test_decoder_corrupt_counts_masks_truncations_and_limits():
    r=record(toy(),[[0,2,6,8],[0,2,6,8],[0,1,8]]);blob=encode_bytes(r)
    for i in range(len(blob)):
        with pytest.raises(ValueError):decode_bytes(blob[:i])
    for offset,value,fmt in [(0,b'NOPE','4s'),(5,9,'B'),(8,1,'I'),(12,2**32-1,'I'),(16,2**32-1,'I'),(20,2**32-1,'I'),(header_bytes(r)+12,0,'B')]:
        b=bytearray(blob);struct.pack_into('<'+fmt,b,offset,value)
        with pytest.raises(ValueError):decode_bytes(b)
    with pytest.raises(ValueError):decode_bytes(blob+b'0')
    rng=random.Random(55)
    for _ in range(80):
        b=bytearray(blob);k=rng.randrange(len(b));b[k]^=1<<rng.randrange(8)
        try:v=decode_bytes(b)
        except ValueError:continue
        # A structurally valid mutation is not a geometric certificate.
        try:a=audit_bytes(toy(),v,epsilon=toy()['epsilon'])
        except ValueError:continue
        assert a['valid'] in (True,False)
    with pytest.raises(ValueError):unwrap_zlib(wrap_zlib(blob)+b'bad')

def test_source_negative_zero_and_audit_timeout():
    d={'x':[-0.,1.],'series':[[-0.,1.],[1.,2.]],'epsilon':0};r=record(d,[[0,1]]*2)
    r['curves'][0]['y'][0]=0.
    assert not audit_bytes(d,r,epsilon=0)['valid']
    assert audit_bytes(d,r,epsilon=0,deadline=time.perf_counter()-1)['validity']=='unknown'

@pytest.mark.parametrize('options',[{'time_limit':0},{'graph_memory_bytes':0},{'max_nodes':0},{'state_memory_bytes':0},{'mode':'fast'}])
def test_budget_fallback_valid_data_no_false_certificate(options):
    d=toy();r=simplify_bytes(**d,method='joint',**options)
    assert audit_many(d,r,epsilon=d['epsilon'])['valid']
    assert r['lower_bound']<=r['upper_bound'] and r['lower_bound']<=header_bytes(r)+153
    assert not r['optimal'] or r['file_bytes']==header_bytes(r)+153

def test_small_full_output_oracle_and_frozen_auditor_agree():
    rng=random.Random(514)
    for p,n in [(2,4),(2,5),(3,4)]:
        for sample in range(4):
            d={'x':[0.,.5,2.,4.,9.][:n],'series':[[rng.randrange(-2,3) for _ in range(n)] for _ in range(p)],'epsilon':[sample%3]*p}
            choices=[(0,)+tuple(i+1 for i in range(n-2) if mask>>i&1)+(n-1,) for mask in range(1<<(n-2))];best=None
            for ids in itertools.product(choices,repeat=p):
                r=record(d,ids);a=audit_bytes(d,r,epsilon=d['epsilon']);b=audit_many(d,r,epsilon=d['epsilon'])
                assert a['valid']==b['valid']
                if a['valid']:
                    cost=len(encode_bytes(r));best=cost if best is None else min(best,cost)
            r=simplify_bytes(**d,method='joint',time_limit=5,max_nodes=10000)
            assert r['optimal'] and r['file_bytes']==best


def test_best_response_can_increase_vertices_to_reduce_real_bytes():
    from relispline.many_input import validate_many
    from relispline.many_graph import ShapeGraph
    from relispline.many_conflicts import Conflicts
    from relispline.byte_search import WeightedPaths,byte_best_response,payload
    d=toy();x,y,eps,pairs,names=validate_many(d['x'],d['series'],d['epsilon']);deadline=time.perf_counter()+5
    graphs=[ShapeGraph(x,v,e,'filtered',deadline,1024**2) for v,e in zip(y,eps)]
    paths=((0,3,8),(0,2,6,8),(0,1,8));accepted=[]
    def accept(ids):
        r=record(d,ids);assert audit_many(d,r,epsilon=d['epsilon'])['valid'];accepted.append(ids);return True
    new,stats=byte_best_response(paths,WeightedPaths(graphs,deadline),Conflicts(graphs,pairs,deadline),accept,deadline)
    assert sum(map(len,new))==11 and payload(new)==153 and payload(paths)==158
    assert len(encode_bytes(record(d,new)))==len(encode_bytes(record(d,paths)))-5 and accepted


@pytest.mark.parametrize('layout',LAYOUTS)
def test_wire_nonfinite_duplicates_large_declared_n_and_unordered_time(layout):
    d=toy();r=record(d,[[0,1,8]]*3);blob=encode_bytes(r,layout);H=header_bytes(r)
    step=36 if layout=='common_fixed' else 20 if layout=='independent_fixed' else 37
    y_offset=H+(13 if layout=='shared_events_fixed' else 12)
    for offset,value,fmt in [(H+4,float('nan'),'d'),(y_offset,float('inf'),'d'),(H+step,0,'I'),(H+step+4,-1.,'d'),(8,2**32-1,'I')]:
        bad=bytearray(blob);struct.pack_into('<'+fmt,bad,offset,value)
        with pytest.raises(ValueError):decode_bytes(bad)
