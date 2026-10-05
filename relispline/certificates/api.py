"""Portable entry points around the frozen research engine."""
import math,numbers,time
from ..many_input import validate_many
from .common import full

METHODS=('full_graph_none','full_graph_endpoints','pregraph_closure')


def _data(x,series,epsilon,relations='all',names=None):
    x,ys,eps,pairs,names=validate_many(x,series,epsilon,relations,names)
    return dict(x=x.tolist(),series=[y.tolist() for y in ys],epsilon=list(eps),relations=list(pairs),names=list(names))


def _budget(value):
    if isinstance(value,bool) or not isinstance(value,numbers.Real) or not math.isfinite(value) or value<0:
        raise ValueError('core_budget must be finite and nonnegative')
    return float(value)


def certify_vertices(x,series,*,epsilon,relations='all',names=None,core_budget=60):
    """Return conservative domains and necessary indices, not a feasible output.

    Incomplete roots contribute no claims; previously completed joins survive.
    This routine requires NumPy only and does not invoke an encoder.
    """
    from .engine import span_superdomain,pregraph_certificates
    d=_data(x,series,epsilon,relations,names);budget=_budget(core_budget)
    start=time.perf_counter()
    upper,spans=span_superdomain(d,start+budget*.35)
    forced,certificate=pregraph_certificates(d,upper,start+budget)
    return dict(names=d['names'],forced_indices=[sorted(v) for v in forced],point_lower_bound=sum(map(len,forced)),
                bound_units='total_vertices',upper_spans=upper,span=spans,certificate=certificate,
                seconds=time.perf_counter()-start,scope='Necessary original vertices for all legal strict outputs; no byte lower bound')


def decode_certified(blob):
    """Decode delivered research files without an external source dictionary."""
    from .codec import unwrap,decode_file
    from .value_codec import decode_values
    raw=unwrap(blob) if blob[:4]==b'RLT1' else None
    if raw is not None and raw[:4] in (b'RRF1',b'RRP1'):return decode_values(raw)
    return decode_file(blob)


def compress_certified(x,series,*,epsilon,relations='all',names=None,method='pregraph_closure',core_budget=60):
    """Return an audited file and candidate bounds using the frozen r1 pipeline.

    Core budget excludes the separately measured original reference, fixed
    15-second repair allowance, encoding and audits. It is not a wall-time cap.
    Delivery cannot exceed the full-input reference constructed in this call.
    A candidate's point bound is never attached to a different delivered output.
    """
    from .formats import fair_formats
    from .pipeline import run
    from .audit import audit
    if method not in METHODS:raise ValueError('unknown certificate method')
    d=_data(x,series,epsilon,relations,names);budget=_budget(core_budget);start=time.perf_counter()
    baseline,entries,baseline_info=fair_formats(d,full(d))
    if not baseline or not baseline[3]['valid']:raise RuntimeError('No audited original reference')
    baseline_seconds=time.perf_counter()-start
    identity=[tuple(range(len(d['x']))) for _ in d['series']]
    candidate,details=run(d,method,budget,incumbent=identity)
    selected=candidate if candidate and len(candidate[0])<len(baseline[0]) else baseline
    decoded=decode_certified(selected[0]);then=time.perf_counter()
    checked=audit(d,decoded,metrics=False,deadline=then+90)
    if not checked['valid']:raise RuntimeError('Delivered file failed independent audit')
    from .. import __version__
    return selected[0],dict(package_version=__version__,method=method,status='delivered',valid=True,
        baseline_bytes=len(baseline[0]),baseline_seconds=baseline_seconds,baseline_selected=baseline[1],
        baseline_formats=entries,baseline_measurement=baseline_info,candidate=details,
        delivered_bytes=len(selected[0]),delivered_from='candidate' if selected is candidate else 'full_original_reference',
        delivered_P=sum(len(c['indices']) for c in decoded['curves']),delivered_selected=selected[1],
        delivered_audit=checked,delivered_audit_seconds=time.perf_counter()-then,total_seconds=time.perf_counter()-start,
        not_larger_than_constructed_reference=True,compressed_file_optimal=False,
        scope='Experimental original-vertex point certificates; minimum among completed encoded candidates and the constructed reference')
