"""Input/representation parsing shared by independent-grid APIs and auditors."""
from collections.abc import Mapping
from itertools import combinations
import numbers
import numpy as np
from .core import validate_input

def validate_many(x,series,epsilon,relations='all',names=None):
    if isinstance(series,Mapping):
        if names is not None:raise ValueError('names must be omitted for a series mapping')
        names=list(series);values=list(series.values())
    else:
        try:values=list(series)
        except TypeError as e:raise ValueError('series must contain 2 to 8 curves') from e
    p=len(values)
    if not 2<=p<=8:raise ValueError('series must contain 2 to 8 curves (curve by sample)')
    if names is None:names=[f'C{i+1}' for i in range(p)]
    else:names=list(names)
    if len(names)!=p or any(not isinstance(s,str) or not s or len(s)>128 for s in names) or len(set(names))!=p:
        raise ValueError('curve names must be unique nonempty strings, at most 128 characters')
    if isinstance(epsilon,numbers.Real):eps=[epsilon]*p
    else:
        try:eps=list(epsilon)
        except TypeError as e:raise ValueError('epsilon must be a scalar or one tolerance per curve') from e
        if len(eps)!=p:raise ValueError('epsilon requires one tolerance per curve')
    curves=[];tolerances=[]
    try:axis=list(x)
    except TypeError as e:raise ValueError('x must be a numeric sequence') from e
    for values_c,eps_c in zip(values,eps):
        xx,yy,_,ee=validate_input(axis,values_c,values_c,eps_c)
        curves.append(yy);tolerances.append(ee)
    if isinstance(relations,str):
        if relations!='all':raise ValueError('relations must be all or explicit curve pairs')
        pairs=list(combinations(range(p),2))
    else:
        pairs=[]
        try:raw=list(relations)
        except TypeError as e:raise ValueError('invalid relations') from e
        for pair in raw:
            if isinstance(pair,str):raise ValueError('each relation must have two curve identifiers')
            try:pair=list(pair)
            except TypeError as e:raise ValueError('invalid relation pair') from e
            if len(pair)!=2:raise ValueError('each relation requires two curves')
            ids=[]
            for c in pair:
                if isinstance(c,str):
                    if c not in names:raise ValueError('unknown relation curve name')
                    ids.append(names.index(c))
                elif isinstance(c,(bool,np.bool_)) or not isinstance(c,numbers.Integral) or not 0<=c<p:
                    raise ValueError('relation indices must be integers in range')
                else:ids.append(int(c))
            a,b=sorted(ids)
            if a==b or (a,b) in pairs:raise ValueError('self and duplicate relations are not allowed')
            pairs.append((a,b))
        pairs.sort()
    return xx,tuple(curves),tuple(tolerances),tuple(pairs),tuple(names)

def output_curves(x,ys,indices,names):
    return [{'name':name,'indices':[int(i) for i in ids],'x':[float(x[i]) for i in ids],
             'y':[float(y[i]) for i in ids]} for name,y,ids in zip(names,ys,indices)]
