"""Check saved r0/r1 rows against raw attempts and selected source/file hashes."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('--reaudit',action='store_true',help='Decode and independently audit all r1 delivered files; no selector run');args=p.parse_args()
    entries=json.loads((args.evidence/'manifest.json').read_text(encoding='utf-8'))['entries']
    mapping={r['original_path']:r for r in entries if r.get('original_path')}
    summary=json.loads((ROOT/'results/interruption-r1.json').read_text(encoding='utf-8'))['summary']['rows']
    checked=reopened=0
    for row in summary:
        source_study='dcc_closeout' if row['version']=='r1' else 'dcc_rigidity'
        record=mapping[f'results/{source_study}/final/{row["attempt"]}.json']
        path=args.evidence/record['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
        raw=json.loads(path.read_text(encoding='utf-8'));candidate=raw.get('candidate',{})
        assert row['baseline_bytes']==raw['baseline_bytes'] and row['delivered_bytes']==raw['delivered_bytes']
        assert row['candidate_L']==candidate.get('L') and row['candidate_P']==candidate.get('P')
        assert row['total_seconds']==raw['total_seconds'] and row['valid']==raw['valid']
        if row['version']=='r1':
            assert row['candidate_bytes']==candidate.get('candidate_bytes')
            file_record=mapping[raw['delivered_path'].replace('\\','/')];blob=(args.evidence/file_record['path']).read_bytes()
            assert len(blob)==raw['delivered_bytes'] and hashlib.sha256(blob).hexdigest()==raw['delivered_sha256']
            if args.reaudit:
                from relispline.certificates import decode_certified
                from relispline.certificates.audit import audit
                source=json.loads((args.evidence/'data'/f'{row["label"]}.json').read_text(encoding='utf-8'))['input'];n=row['n']
                d={**source,'x':source['x'][:n],'series':[y[:n] for y in source['series']]}
                assert audit(d,decode_certified(blob),metrics=False)['valid'],row
                reopened+=1
        checked+=1
    assert checked==36
    print(json.dumps({'passed':True,'raw_attempt_rows':checked,'r1_files_reaudited':reopened,'scope':'Read saved observations; no experiment or selector rerun'}))


if __name__=='__main__':main()
