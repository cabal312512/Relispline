"""Representation construction without machine-specific paths."""
import itertools
def pairs(d):return list(itertools.combinations(range(len(d['series'])),2)) if d.get('relations','all')=='all' else list(map(tuple,d['relations']))

def output(d,ids):
 names=d.get('names',[f'C{i+1}' for i in range(len(ids))])
 return {'input_samples_per_curve':len(d['x']),'names':names,'epsilon':d['epsilon'],'protected_relations':pairs(d),
 'curves':[dict(name=name,indices=list(map(int,ii)),x=[d['x'][i] for i in ii],y=[y[i] for i in ii]) for name,y,ii in zip(names,d['series'],ids)]}

def full(d):return output(d,[range(len(d['x'])) for _ in d['series']])
