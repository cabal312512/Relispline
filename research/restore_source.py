"""Reconstruct a hash-verified historical source snapshot into a new directory."""
import argparse,json,hashlib,shutil
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('snapshot');p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    mapping=json.loads((a.evidence/'source/snapshots.json').read_text(encoding='utf-8'))
    if a.snapshot not in mapping:raise ValueError('Available snapshots: '+', '.join(mapping))
    if a.out.exists():raise FileExistsError('Use a new destination')
    a.out.mkdir(parents=True);root=a.out.resolve()
    for rel,item in mapping[a.snapshot].items():
        target=(root/rel).resolve()
        if not target.is_relative_to(root):raise ValueError('Unsafe snapshot path')
        b=(a.evidence/'source/objects'/item['sha256']).read_bytes()
        assert hashlib.sha256(b).hexdigest()==item['sha256']
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
    # Redundant historical prose was intentionally excluded. Supply the build
    # metadata's readme without pretending to restore the original report.
    if (root/'pyproject.toml').exists() and not (root/'README.md').exists():
        (root/'README.md').write_text('# Historical research source\n\nReconstructed snapshot '+a.snapshot+'. Numerical files follow the evidence source map. This generated readme only satisfies package metadata; see the current Relispline research documentation.\n',encoding='utf-8')
    print(f'Restored {len(mapping[a.snapshot])} files. Historical package names are intentional.')
if __name__=='__main__':main()
