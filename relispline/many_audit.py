"""Whole-output independent-grid audit; imports no search/edge/cut predicates.

Reuse only frozen whole-curve rational interpolation, error and zero-profile
auditing. Per-curve errors remain separate; a shared grid is diagnostic only.
"""
from collections.abc import Mapping
from .audit import (_curve,_max_error,_profile,_source_preserved,_relation_witness,
                    _display,_event_json,_q)
from .many_input import validate_many

def audit_many(original,simplified,*,epsilon,relations='all'):
    if not isinstance(original,Mapping):raise ValueError('original requires x and series')
    try:x,ys,eps,pairs,names=validate_many(original['x'],original['series'],epsilon,relations,original.get('names'))
    except KeyError as e:raise ValueError('original requires x and series') from e
    curves=simplified.get('curves') if isinstance(simplified,Mapping) else simplified
    if not isinstance(curves,(list,tuple)) or len(curves)!=len(ys):raise ValueError('output requires one x/y curve per input curve')
    old=[_curve(x,y,f'original.{name}') for name,y in zip(names,ys)];new=[]
    reports=[];witness=None
    for c,(o,item) in enumerate(zip(old,curves)):
        if not isinstance(item,Mapping):raise ValueError('each output curve requires x and y')
        try:n=_curve(item['x'],item['y'],f'output.{names[c]}')
        except KeyError as e:raise ValueError('output requires x and y') from e
        if (o.x[0],o.x[-1])!=(n.x[0],n.x[-1]):raise ValueError('output must retain the original closed domain endpoints')
        new.append(n);source,bad=_source_preserved(o,n);index_ok=True
        if 'indices' in item:
            indices=item['indices']
            original_positions={t:i for i,t in enumerate(o.x)}
            expected=[original_positions[t] for t in n.x] if source else None
            index_ok=isinstance(indices,list) and all(isinstance(i,int) and not isinstance(i,bool) for i in indices) and indices==expected
        error,location=_max_error(o,n);within=error<=_q(eps[c],'epsilon')
        reports.append({'curve':c,'name':names[c],'vertices':len(n.x),'source_vertices_preserved':source,'declared_indices_valid':index_ok,
                        'error_within_bound':within,'epsilon':eps[c],'epsilon_exact':str(_q(eps[c],'epsilon')),
                        'max_error':_display(error),'max_error_exact':str(error),'error_x':_display(location),'error_x_exact':str(location)})
        if witness is None and (not source or not index_ok):witness={'kind':'source_vertex','curve':c,'x_exact':str(bad) if bad is not None else None}
        if witness is None and not within:witness={'kind':'error','curve':c,'x_exact':str(location),'error_exact':str(error)}
    relation_reports=[]
    for a,b in pairs:
        op,sp=_profile(old[a],old[b]),_profile(new[a],new[b])
        valid=op.zeros==sp.zeros and op.signs==sp.signs
        failed=None if valid else _relation_witness(old[a],old[b],new[a],new[b],op,sp)
        if failed:failed={**failed,'curves':[a,b],'names':[names[a],names[b]]}
        if witness is None and failed:witness=failed
        relation_reports.append({'curves':[a,b],'valid':valid,'original_events':[_event_json(e) for e in op.events],
                                 'output_events':[_event_json(e) for e in sp.events],'witness':failed})
    source_ok=all(r['source_vertices_preserved'] and r['declared_indices_valid'] for r in reports)
    error_ok=all(r['error_within_bound'] for r in reports);relation_ok=all(r['valid'] for r in relation_reports)
    valid=source_ok and error_ok and relation_ok;shared=all(n.x==new[0].x for n in new)
    return {'schema_version':4,'mode':'independent_strict','valid':valid,'validity':'valid' if valid else 'invalid',
            'source_vertices_preserved':source_ok,'independent_original_contract':source_ok,
            'common_indices_contract':source_ok and shared,'error_within_bound':error_ok,'relation_preserved':relation_ok,
            'protected_relations':[list(pair) for pair in pairs],'protects_all_pairs':len(pairs)==len(ys)*(len(ys)-1)//2,
            'total_vertices':sum(len(n.x) for n in new),'per_curve_vertices':[len(n.x) for n in new],
            'union_timestamps':len(set(t for n in new for t in n.x)),'curves':reports,'relations':relation_reports,
            'witness':witness,'optimality':'not_assessed','numeric_policy':'exact rational meaning of validated binary64 input',
            'trust_boundary':'Requires full original data; output metadata and hashes do not prove validity or optimality.'}
