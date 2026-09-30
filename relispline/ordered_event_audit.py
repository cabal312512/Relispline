"""Independent continuous-output audit for ordered, possibly overlapping windows.

No optimizer, event prefix, shortcut or dynamic-programming code is imported.
Only the frozen auditor's rational parsing/interpolation and strict fallback are
shared. Events are rebuilt from complete zero components; errors are maximized
over merged affine breakpoints. See DESIGN_PHASE3.md for the exact contract.
"""
from __future__ import annotations

from fractions import Fraction
from .audit import _prepare, _display, _q, audit_pair

MODE = "event_window_ordered"


def _sign(v):
    return int(v > 0)-int(v < 0)


def _events(a, b):
    grid = sorted(set(a.x) | set(b.x))
    values = [u-v for u,v in zip(a.on(grid),b.on(grid))]
    events = []
    k = 0
    while k < len(grid):
        if values[k] == 0:
            end = k
            while end+1 < len(grid) and values[end+1] == 0:
                end += 1
            left = _sign(values[k-1]) if k else None
            right = _sign(values[end+1]) if end+1 < len(grid) else None
            kind = ("overlap" if end != k else "crossing_up" if (left,right)==(-1,1)
                    else "crossing_down" if (left,right)==(1,-1) else "contact")
            events.append({"kind":kind,"start":grid[k],"end":grid[end],"left_sign":left,"right_sign":right})
            k = end+1
        else:
            if k+1 < len(grid) and values[k]*values[k+1] < 0:
                # Weighted location; optimizer uses a different residual test.
                t = (abs(values[k+1])*grid[k]+abs(values[k])*grid[k+1])/(abs(values[k])+abs(values[k+1]))
                events.append({"kind":"crossing_up" if values[k]<0 else "crossing_down",
                               "start":t,"end":t,"left_sign":_sign(values[k]),"right_sign":_sign(values[k+1])})
            k += 1
    return events


def _event_json(e):
    return {"kind":e["kind"],"type":e["kind"],"start":_display(e["start"]),"start_exact":str(e["start"]),
            "end":_display(e["end"]),"end_exact":str(e["end"]),"left_sign":e["left_sign"],"right_sign":e["right_sign"]}


def _classify(a,b,delta):
    if delta < 0: raise ValueError("delta must be nonnegative")
    events = _events(a,b)
    reasons = []
    if a.y[0] == b.y[0] or a.y[-1] == b.y[-1]: reasons.append("endpoint_zero")
    if any(e["kind"]=="contact" for e in events): reasons.append("contact")
    if any(e["kind"]=="overlap" for e in events): reasons.append("overlap")
    crossings = [e for e in events if e["kind"].startswith("crossing_")]
    raw = [(e["start"]-delta,e["start"]+delta) for e in crossings]
    fallback = (["delta_zero"] if delta==0 else [])+reasons
    windows = []
    for k,(e,(lo,hi)) in enumerate(zip(crossings,raw)):
        windows.append({"event_id":k,"event_index":k,"kind":e["kind"],"original_x":_display(e["start"]),
                        "original_x_exact":str(e["start"]),"start":_display(max(a.x[0],lo)),"start_exact":str(max(a.x[0],lo)),
                        "end":_display(min(a.x[-1],hi)),"end_exact":str(min(a.x[-1],hi)),
                        "raw_start_exact":str(lo),"raw_end_exact":str(hi)})
    scope = {"requested_mode":MODE,"effective_mode":"strict" if fallback else MODE,
             "event_type_supported":not reasons,"supported":not fallback,"fallback_to_strict":bool(fallback),
             "fallback_reasons":fallback,"delta":_display(delta),"delta_exact":str(delta),
             "effective_delta":0.0 if fallback else _display(delta),"effective_delta_exact":"0" if fallback else str(delta),
             "crossing_count":len(crossings),"events":[_event_json(e) for e in events],"windows":windows,
             "windows_intersect":any(hi>=next_lo for (_,hi),(next_lo,_) in zip(raw,raw[1:])),
             "window_touches_domain":any(lo<=a.x[0] or hi>=a.x[-1] for lo,hi in raw),
             "initial_sign":_sign(a.y[0]-b.y[0]),"terminal_sign":_sign(a.y[-1]-b.y[-1])}
    return scope,events,crossings


def classify_ordered_input(original, *, delta):
    a,b,_,_,_ = _prepare(original,original,0)
    return _classify(a,b,_q(delta,"delta"))[0]


def audit_ordered_event_window(original, simplified, *, epsilon, delta, numeric_policy="robust"):
    """Audit caller-supplied rules, ignoring mode/delta stored in the result.

    Robust and exact both use exact rational predicates here. Invalid inputs
    raise ValueError; invalid output contracts return a full diagnostic report.
    This audit certifies validity only, never global optimality.
    """
    if numeric_policy not in ("robust","exact"):
        raise ValueError("numeric_policy must be 'robust' or 'exact'")
    oa,ob,sa,sb,eps = _prepare(original,simplified,epsilon)
    delta = _q(delta,"delta")
    scope,original_events,old_cross = _classify(oa,ob,delta)
    output_events = _events(sa,sb)
    new_cross = [e for e in output_events if e["kind"].startswith("crossing_")]
    common = sa.x == sb.x
    source_ok = True
    witness = None if common else {"kind":"common_indices","message":"One common original-index subsequence is required"}
    errors,locations = {},{}
    for name,old,new in (("a",oa,sa),("b",ob,sb)):
        source = dict(zip(old.x,old.y))
        for t,v in zip(new.x,new.y):
            if source.get(t) != v:
                source_ok = False
                witness = witness or {"kind":"source_vertex","curve":name,"x_exact":str(t)}
        grid = sorted(set(old.x)|set(new.x))
        differences = [abs(u-v) for u,v in zip(old.on(grid),new.on(grid))]
        k = max(range(len(grid)),key=lambda k:differences[k])
        errors[name],locations[name] = differences[k],grid[k]
    shape_ok = all(e<=eps for e in errors.values())
    only_cross = len(new_cross)==len(output_events)
    same_count = len(old_cross)==len(new_cross)
    same_direction = same_count and all(u['kind']==v['kind'] for u,v in zip(old_cross,new_cross))
    initial_ok = scope['initial_sign']==_sign(sa.y[0]-sb.y[0])
    terminal_ok = scope['terminal_sign']==_sign(sa.y[-1]-sb.y[-1])
    effective_delta = Fraction(0) if scope['fallback_to_strict'] else delta
    matches = []
    for k,(u,v) in enumerate(zip(old_cross,new_cross)):
        shift = v['start']-u['start']
        lo,hi = max(oa.x[0],u['start']-effective_delta),min(oa.x[-1],u['start']+effective_delta)
        matches.append({'event_id':k,'event_index':k,'kind':u['kind'],'simplified_kind':v['kind'],
                        'original_x':_display(u['start']),'original_x_exact':str(u['start']),
                        'simplified_x':_display(v['start']),'simplified_x_exact':str(v['start']),
                        'displacement':_display(shift),'displacement_exact':str(shift),
                        'absolute_displacement':_display(abs(shift)),'absolute_displacement_exact':str(abs(shift)),
                        'window_start':_display(lo),'window_start_exact':str(lo),'window_end':_display(hi),'window_end_exact':str(hi),
                        'within_delta':abs(shift)<=effective_delta,'direction_preserved':u['kind']==v['kind'],
                        'window_semantics':'clipped_effective_contract; output roots must remain internal'})
    shifts_ok = same_count and all(m['within_delta'] for m in matches)
    if scope['fallback_to_strict']:
        strict = audit_pair(original,simplified,epsilon=epsilon,numeric_policy=numeric_policy)
        relation_ok = strict['relation_preserved']
        strict_relation = relation_ok
        witness = witness or strict['witness']
    else:
        relation_ok = only_cross and same_count and same_direction and initial_ok and terminal_ok and shifts_ok
        strict_relation = only_cross and same_count and same_direction and initial_ok and terminal_ok and all(m['displacement_exact']=='0' for m in matches)
        if not only_cross:
            witness = witness or {'kind':'unsupported_output_event','event':_event_json(next(e for e in output_events if not e['kind'].startswith('crossing_')))}
        if not same_count: witness = witness or {'kind':'event_count','original_count':len(old_cross),'simplified_count':len(new_cross)}
        if not same_direction: witness = witness or {'kind':'event_direction'}
        if not initial_ok or not terminal_ok: witness = witness or {'kind':'boundary_sign'}
        if same_count and not shifts_ok:
            witness = witness or {**next(m for m in matches if not m['within_delta']),'kind':'event_displacement','delta_exact':str(delta)}
    if not shape_ok:
        name = next(k for k,e in errors.items() if e>eps)
        witness = witness or {'kind':'error','curve':name,'x_exact':str(locations[name]),'error_exact':str(errors[name]),'epsilon_exact':str(eps)}
    maximum = max((Fraction(m['absolute_displacement_exact']) for m in matches),default=Fraction(0)) if same_count else None
    valid = common and source_ok and shape_ok and relation_ok
    return {**{k:v for k,v in scope.items() if k!='events'},'mode':MODE,'valid':valid,'validity':'valid' if valid else 'invalid',
            'status':'valid' if valid else 'invalid','numeric_policy':'exact rational interpretation of supplied stored values',
            'epsilon':_display(eps),'epsilon_exact':str(eps),'source_vertices_preserved':source_ok,'shared_x':common,
            'common_indices_contract':source_ok and common,'error_within_bound':shape_ok,
            'max_error':{k:_display(v) for k,v in errors.items()},'max_error_exact':{k:str(v) for k,v in errors.items()},
            'error_locations':{k:_display(v) for k,v in locations.items()},'error_locations_exact':{k:str(v) for k,v in locations.items()},
            'relation_preserved':strict_relation,'strict_relation_preserved':strict_relation,'relation_contract_valid':relation_ok,
            'event_count_equal':same_count,'event_directions_preserved':same_direction,'displacement_within_delta':shifts_ok,
            'initial_sign_preserved':initial_ok,'terminal_sign_preserved':terminal_ok,
            'events':{'original':[_event_json(e) for e in original_events],'simplified':[_event_json(e) for e in output_events]},
            'event_matches':matches,'max_crossing_displacement':_display(maximum) if maximum is not None else None,
            'max_crossing_displacement_exact':str(maximum) if maximum is not None else None,
            'witness':witness,'optimality':'not_assessed_by_validity_auditor'}
