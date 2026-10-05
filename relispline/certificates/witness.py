"""Independent endpoint witness check: no graph or certificate-engine imports."""
from fractions import Fraction as Q
from .common import pairs


def verify_witness(d,upper,certificate):
    """Recompute domain obstructions and every join that adds necessary indices.

    Redundant joins have exact root metadata checked. This verifies the claimed
    necessary set, not propagation completeness or a global byte optimum.
    """
    x=[Q(float(v)) for v in d['x']];ys=[[Q(float(v)) for v in y] for y in d['series']]
    eps=[Q(float(v)) for v in d['epsilon']];n=len(x);allowed=set(pairs(d))
    assert len(upper)==len(ys)
    obstructions=checked=0
    for c,y in enumerate(ys):
        assert len(upper[c])==n
        for i,U in enumerate(upper[c]):
            assert type(U) is int and i<=U<n
            if U==n-1:continue
            lows=[];highs=[]
            for j in range(i+1,U+1):
                gap=x[j]-x[i];lows.append((y[j]-y[i]-eps[c])/gap);highs.append((y[j]-y[i]+eps[c])/gap)
            assert lows and max(lows)>min(highs)
            obstructions+=1
    forced=[{0,n-1} for y in ys]
    proofs=certificate['proofs'];assert certificate['roots_completed']==len(proofs)
    for proof in proofs:
        k=proof['cell'];a,b=proof['pair'];assert (a,b) in allowed and 0<=k<n-1
        u=ys[a][k]-ys[b][k];v=ys[a][k+1]-ys[b][k+1];assert u*v<0
        t=Q(proof['root']);assert t==x[k]+(x[k+1]-x[k])*u/(u-v)
        additions=proof['necessary_endpoints'];assert len(additions)==2
        if all(set(ff)<=forced[c] for c,ff in zip((a,b),additions)):continue
        maps=[];constant=[]
        for c in (a,b):
            y=ys[c];flat=all(v==y[0] for v in y);constant.append(flat)
            if flat:maps.append({y[0]:None});continue
            m={}
            for i in range(k+1):
                for j in range(k+1,upper[c][i]+1):
                    value=y[i]+(y[j]-y[i])*(t-x[i])/(x[j]-x[i]);m.setdefault(value,[]).append((i,j))
            maps.append(m)
        common=set(maps[0])&set(maps[1]);assert common
        for c,m,flat,ff in zip((a,b),maps,constant,additions):
            if flat:intersection=({0} if k==0 else set())|({n-1} if k==n-2 else set())
            else:
                choices=[e for value in common for e in m[value]];intersection=set(choices[0])
                for edge in choices[1:]:intersection.intersection_update(edge)
            assert intersection==set(ff)
            forced[c].update(ff)
        checked+=1
    assert sum(map(len,forced))==certificate['forced_points']
    return dict(valid=True,forced_indices=[sorted(v) for v in forced],domain_obstructions_checked=obstructions,
                root_metadata_checked=len(proofs),force_adding_joins_recomputed=checked,
                scope='Necessary-point witness check; no solver predicate imported')
