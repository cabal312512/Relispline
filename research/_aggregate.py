"""Historical byte-result aggregation, unchanged arithmetic; see evidence source map."""
import gzip,json,statistics as st
from collections import defaultdict
from pathlib import Path

def load(folder):
    rows=[];bad=[]
    for p in sorted(folder.glob('*.jsonl.gz')):
        try:
            with gzip.open(p,'rt',encoding='utf-8') as f:
                for s in f:rows.append(json.loads(s))
        except (EOFError,OSError,ValueError) as e:bad.append({'path':str(p.relative_to(ROOT)),'error':repr(e)})
    return rows,bad

def med(rs,f):return st.median(f(r) for r in rs)

def coding(r,name,transport='raw_bytes'):return next(v[transport] for v in r['formats'] if v['layout']==name)

def layout_measurements(rs):
    """A common layout can be applicable in only some timed repetitions."""
    names=sorted({f['layout'] for r in rs for f in r['formats']});out={}
    for name in names:
        values=[f for r in rs for f in r['formats'] if f['layout']==name]
        out[name]={'raw_bytes':st.median(f['raw_bytes'] for f in values),'zlib_bytes':st.median(f['zlib_bytes'] for f in values),
                   'decode_seconds':st.median(f['seconds']['decode'] for f in values),'applicable_repeats':len(values),'total_repeats':len(rs)}
    return out

def organize(rows):
    out={}
    for r in rows:
        if r.get('status','measured')!='measured':continue
        out.setdefault(json.dumps(r['case'],sort_keys=True),{}).setdefault(r['method'],[]).append(r)
    return out

def groups_mean(rows,fields):
    sources=defaultdict(lambda:defaultdict(list))
    for r in rows:sources[r['case']['source']][r['case'].get('record','house')].append(r)
    result=[]
    for source,records in sources.items():
        report={'source':source,'record_or_block_count':len(records),'configuration_count':sum(map(len,records.values()))}
        for field in fields:
            values=[r[field] for rs in records.values() for r in rs if r.get(field) is not None]
            means=[st.mean(r[field] for r in rs if r.get(field) is not None) for rs in records.values() if any(r.get(field) is not None for r in rs)]
            report[field]={'record_mean':st.mean(means) if means else None,'range':[min(values),max(values)] if values else None,'positive':sum(v>0 for v in values),'zero':sum(v==0 for v in values),'negative':sum(v<0 for v in values)}
        result.append(report)
    return result

def table_a(rows):
    cases=[]
    for key,methods in organize(rows).items():
        for method,rs in methods.items():
            old=med(rs,lambda r:r['old_file_bytes']);raw=med(rs,lambda r:coding(r,'shared_events_fixed'))
            oldlayout='CG04_common' if method=='common_exact' else 'CG04_independent'
            oldz=med(rs,lambda r:coding(r,oldlayout,'zlib_bytes'));newz=med(rs,lambda r:coding(r,'shared_events_fixed','zlib_bytes'))
            cases.append({'case':json.loads(key),'old_partition':'scale' if '/scale/' in rs[0]['source_path'].replace('\\','/') else 'final','method':method,'old_bytes':old,'shared_bytes':raw,'reduction_percent':100*(1-raw/old),'old_zlib_bytes':oldz,'shared_zlib_bytes':newz,'zlib_reduction_percent':100*(1-newz/oldz),
                          'layouts':layout_measurements(rs)})
    selected=[r for r in cases if r['method']=='witness_search' and r['old_partition']=='final']
    # Phase4 scale records have their own partition field; retain all detailed rows.
    return {'cases':cases,'source_strata':groups_mean(selected,['reduction_percent','zlib_reduction_percent'])}

def tables_bc(rows):
    b=[];c=[];status_counts={};method_cases=defaultdict(list)
    for key,methods in organize(rows).items():
        case=json.loads(key);summaries={}
        for method,rs in methods.items():
            values=[r['result'] for r in rs];summary={'shared_bytes':med(rs,lambda r:coding(r,'shared_events_fixed')),'vertices':med(rs,lambda r:r['result']['total_vertices']),
               'union_times':med(rs,lambda r:len(set().union(*(set(v['indices']) for v in r['result']['curves'])))),
               'seconds':med(rs,lambda r:r['result'].get('timing_seconds',{}).get('end_to_end',r['measurement_seconds'])),'whole_measurement_seconds':med(rs,lambda r:r['measurement_seconds']),
               'optimal_all_repeats':all(v.get('optimal',False) for v in values),'valid_all_repeats':all(v.get('validity','valid')=='valid' for v in values),
               'bound_units':values[0].get('bound_units'),'lower_bound':med(rs,lambda r:r['result'].get('lower_bound',0)),
               'upper_bound':med(rs,lambda r:r['result'].get('upper_bound',0)),'first_nontrivial_seconds':[v.get('timing_seconds',{}).get('first_nontrivial') for v in values],
               'peak_bytes':max(r['peak_working_set_bytes'] or 0 for r in rs),'repeats':len(rs)}
            summaries[method]=summary;method_cases[method].append(summary)
        item={'case':case,'methods':summaries}
        if all(v in summaries for v in ('point04','br','joint')):
            pp,bb,jj=(summaries[v]['shared_bytes'] for v in ('point04','br','joint'))
            item.update(br_vs_point_percent=100*(1-bb/pp),joint_vs_point_percent=100*(1-jj/pp),joint_vs_br_percent=100*(1-jj/bb))
        b.append(item)
        if 'product' in methods and 'original' in methods:
            pro=methods['product'];orig=methods['original'];size=med(pro,lambda r:r['result']['file_bytes']);baseline=med(orig,lambda r:min(f['zlib_bytes'] for f in r['formats'] if f['layout'] in ('CG04_common','common_fixed')))
            item={'case':case,'product_bytes':size,'original_common_zlib_bytes':baseline,'product_vs_original_percent':100*(1-size/baseline),
                  'product_seconds':med(pro,lambda r:r['result']['timing_seconds']['end_to_end']),'measurement_seconds':med(pro,lambda r:r['measurement_seconds']),
                  'selected':[r['result']['selected']['candidate']+'/'+r['result']['selected']['layout'] for r in pro],
                  'decoded_audit_seconds':med(pro,lambda r:r['result']['selected']['seconds']['audit']),'decode_seconds':med(pro,lambda r:r['result']['selected']['seconds']['decode_transport']),
                  'peak_bytes':max(r['peak_working_set_bytes'] or 0 for r in pro)}
            if 'point04' in methods:
                oldbest=med(methods['point04'],lambda r:min(f['zlib_bytes'] for f in r['formats']));item.update(point_best_reencoded_zlib_bytes=oldbest,product_vs_point_reencoded_percent=100*(1-size/oldbest))
            if 'common04' in methods:
                commonbest=med(methods['common04'],lambda r:min(f['zlib_bytes'] for f in r['formats']));item.update(common_best_zlib_bytes=commonbest,product_vs_common_percent=100*(1-size/commonbest))
            # This auxiliary expensive portfolio actually pays every independent
            # method run and every format/audit, never feeds free baselines back.
            repeats=sorted(set(r['repeat'] for rs in methods.values() for r in rs))
            item['all_computed_portfolio_bytes']=st.median(min(min(f['zlib_bytes'] for f in r['formats']) for rs in methods.values() for r in rs if r['repeat']==repeat) for repeat in repeats)
            item['all_computed_portfolio_seconds']=st.median(sum(r['measurement_seconds'] for rs in methods.values() for r in rs if r['repeat']==repeat) for repeat in repeats)
            c.append(item)
    for method,rs in method_cases.items():
        status_counts[method]={'cases':len(rs),'optimal_cases':sum(r['optimal_all_repeats'] for r in rs),'valid_cases':sum(r['valid_all_repeats'] for r in rs),'median_seconds':st.median(r['seconds'] for r in rs),'max_seconds':max(r['seconds'] for r in rs),'peak_bytes':max(r['peak_bytes'] for r in rs)}
    return {'table_b':b,'table_b_strata':groups_mean(b,['br_vs_point_percent','joint_vs_point_percent','joint_vs_br_percent']),
            'table_c':c,'table_c_strata':groups_mean(c,['product_vs_original_percent','product_vs_point_reencoded_percent','product_vs_common_percent']),
            'methods':status_counts,'joint_vs_br_counts':{key:sum((r.get('joint_vs_br_percent',0)>0 if key=='joint_smaller' else r.get('joint_vs_br_percent',0)<0 if key=='br_smaller' else r.get('joint_vs_br_percent',0)==0) for r in b if 'joint_vs_br_percent' in r) for key in ['joint_smaller','br_smaller','tie']}}
