"""Verify all curated record hashes and reconstructible source objects."""
import argparse,hashlib,json
from pathlib import Path
def main():
    a=argparse.ArgumentParser();a.add_argument('directory',type=Path);p=a.parse_args().directory.resolve()
    m=json.loads((p/'manifest.json').read_text(encoding='utf-8'))
    for r in m['entries']:
        path=(p/r['path']).resolve()
        assert path.is_relative_to(p)
        b=path.read_bytes();assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256'],r['path']
    ss=json.loads((p/'source/snapshots.json').read_text(encoding='utf-8'));seen=set()
    for files in ss.values():
        for r in files.values():
            h=r['sha256']
            if h not in seen:
                assert hashlib.sha256((p/'source/objects'/h).read_bytes()).hexdigest()==h
                seen.add(h)
    print(json.dumps({'passed':True,'records':len(m['entries']),'source_objects':len(seen),'snapshots':len(ss)}))
if __name__=='__main__':main()
