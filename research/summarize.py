"""Regenerate complete tables; optionally recompute byte aggregates from raw evidence."""
import argparse,csv,json,hashlib,statistics as st
from pathlib import Path
from _aggregate import tables_bc,table_a
ROOT=Path(__file__).resolve().parents[1]
LABEL={'appliances':'Temperature','eegmmidb':'EEG'}
def csv_write(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,row))+' |' for row in rows])
def load_raw(folder):
    return [json.loads(s) for p in sorted(folder.glob('*.jsonl')) for s in p.read_text(encoding='utf-8').splitlines() if s]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=ROOT/'out/tables');ap.add_argument('--evidence',type=Path);args=ap.parse_args()
    saved=json.loads((ROOT/'research/results/bytes.json').read_text(encoding='utf-8'))
    if args.evidence:
        for name in ['final','scale','large']:
            rows=load_raw(args.evidence/'results/phase5'/(name+'_r1'));r=tables_bc(rows)
            assert len(rows)==saved[name]['rows'],(name,len(rows))
            for k,v in r.items():assert v==saved[name][k],(name,k)
        rows=load_raw(args.evidence/'results/phase5/reencoded04');r=table_a(rows)
        assert len(rows)==saved['encoding_only']['rows']
        assert r=={k:saved['encoding_only'][k] for k in r}
        print('Raw byte rows exactly reproduce all saved configuration aggregates.')
    args.out.mkdir(parents=True,exist_ok=True)
    a=saved['encoding_only'];b=saved['final'];out=['# Tables generated from saved results','',
        'No algorithms are rerun. Reductions are per-configuration percentages, record/block then source means. Timing repetitions are collapsed by median. B = actual bytes; s = seconds. Negative reduction means growth.','',
        '## A. Fixed historical point outputs, encoding only','',
        table(['Source','Raw reduction (%)','Same-zlib reduction (%)'],[[LABEL[r['source']],f"{r['reduction_percent']['record_mean']:.6f}",f"{r['zlib_reduction_percent']['record_mean']:.6f}"] for r in a['source_strata']]),'',
        '## B. Same shared format, new main cohort','',
        table(['Source','BR vs points (%)','Joint vs BR (%)'],[[LABEL[r['source']],f"{r['br_vs_point_percent']['record_mean']:.6f}",f"{r['joint_vs_br_percent']['record_mean']:.6f}"] for r in b['table_b_strata']]),'',
        '## C. Actual files with identical zlib transport','',
        table(['Source','Product vs original (%)','Product vs re-encoded points (%)'],[[LABEL[r['source']],f"{r['product_vs_original_percent']['record_mean']:.6f}",f"{r['product_vs_point_reencoded_percent']['record_mean']:.6f}"] for r in b['table_c_strata']]),'',
        '## Certification and time, 72 main configurations','',
        table(['Method','Certified (objective-specific)','Median s','Maximum configuration median s'],[[m,r['optimal_cases'],f"{r['median_seconds']:.6f}",f"{r['max_seconds']:.6f}"] for m,r in b['methods'].items()]),'',
        'Point/common certificates concern points, not bytes. Product has no global compressed certificate.','']
    rows=[];scale=[]
    for part in ['final','scale','large']:
        for r in saved[part]['table_b']:
            c=r['case']
            for method,v in r['methods'].items():
                rows.append({'partition':part,'source':c['source'],'record':c['record'],'n':c['n'],'p':c['p'],'epsilon':c['epsilon'],'method':method,**{k:v[k] for k in ['shared_bytes','vertices','union_times','seconds','whole_measurement_seconds','optimal_all_repeats','valid_all_repeats','bound_units','lower_bound','upper_bound','peak_bytes','repeats']}})
        for r in saved[part]['table_c']:
            c=r['case'];scale.append({'partition':part,'source':c['source'],'record':c['record'],'n':c['n'],'p':c['p'],'epsilon':c['epsilon'],'product_bytes':r['product_bytes'],'original_bytes':r['original_common_zlib_bytes'],'reduction_percent':r['product_vs_original_percent'],'seconds':r['product_seconds'],'selected':';'.join(r['selected'])})
    csv_write(args.out/'configuration-methods.csv',rows);csv_write(args.out/'configuration-files.csv',scale)
    out+=['## Complete scale and large product rows','',table(['Source','n','p','Product B','Original B','Reduction %','s'],[[LABEL[r['source']],r['n'],r['p'],r['product_bytes'],r['original_bytes'],f"{r['reduction_percent']:.6f}",f"{r['seconds']:.6f}"] for r in scale if r['partition']!='final']),'',
        'CSV companions retain every main/scale configuration, method, bound, certification, validity, memory and measured total.','']
    (args.out/'tables.md').write_text('\n'.join(out),encoding='utf-8')
    (args.out/'provenance.json').write_text(json.dumps({'input':'research/results/bytes.json','sha256':hashlib.sha256((ROOT/'research/results/bytes.json').read_bytes()).hexdigest(),'aggregation':'medians within configuration; record/block then source means; no algorithm calls','raw_recomputed':bool(args.evidence)},indent=2)+'\n')
    print(json.dumps({'method_configurations':len(rows),'product_configurations':len(scale),'out':str(args.out)}))
if __name__=='__main__':main()
