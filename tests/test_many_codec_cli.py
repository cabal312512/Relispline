import json,struct
from pathlib import Path
import pytest
from relispline import simplify_many,audit_many
from relispline.many_codec import encode_many,decode_many,binary_sizes
from relispline.cli import main
from relispline.many_cli import read_many_csv_text

def test_binary_both_layouts_and_exact_coordinate_bits():
    x=[-0.,1,2,3];ys=[[0,1,0,0],[2,2,2,2]]
    for representation in ['common_original','independent_original']:
        r=simplify_many(x,ys,epsilon=.5,representation=representation)
        b=encode_many(r);d=decode_many(b);sizes=binary_sizes(r,b)
        assert len(b)==sizes['data_bytes']+sizes['metadata_bytes']
        assert audit_many({'x':x,'series':ys},d,epsilon=.5)['valid']
        assert struct.pack('<d',d['curves'][0]['x'][0])==struct.pack('<d',-0.)
        assert d['optimality']=='not_carried_by_binary'
        for corrupted in [b[:-1],b+b'x',b'CG03'+b[4:]]:
            with pytest.raises(ValueError):decode_many(corrupted)

def test_csv_cli_actual_binary_roundtrip_and_explicit_audit_contract(tmp_path,capsys):
    src=tmp_path/'many.csv';src.write_text('x,A,B,C\n0,1,0,3\n1,-1,0,3\n2,1,0,3\n')
    out=tmp_path/'result.json';binary=tmp_path/'data.cg04';view=tmp_path/'out.html'
    common=['--columns','A','B','C','--epsilon','2','0','0']
    assert main(['compress-many',str(src),*common,'--relations','none','--out',str(out),'--binary-out',str(binary),'--html-out',str(view)])==0
    assert main(['audit-many',str(src),str(binary),*common,'--relations','none'])==0
    assert main(['audit-many',str(src),str(binary),*common])==1
    assert main(['compress-many',str(src),*common,'--out',str(src)])==2
    captured=capsys.readouterr()
    assert 'CG04' in view.read_text(encoding='utf-8') and 'output must be different' in captured.err

@pytest.mark.parametrize('text',['x,A,B\n0,1,2\n0,2,3','x,A,A\n0,1,2\n1,2,3','x,A,B\n0,True,2\n1,2,3','x,A,B\n0,1,2\n1,2,3,4'])
def test_csv_malformed_rejected(text):
    with pytest.raises(ValueError):
        d=read_many_csv_text(text);simplify_many(**d,epsilon=1)
