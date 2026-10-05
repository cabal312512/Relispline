"""Checksum-pinned transfer of the separately curated certificate evidence."""
import base64,hashlib,json,os,urllib.error,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    manifest=json.loads((ROOT/'research/certificate-evidence-manifest.json').read_text())
    plan=json.loads((ROOT/'research/certificate-release-assets.json').read_text())
    repo=os.environ.get('GITHUB_REPOSITORY','cabal312512/Relispline')
    url=f'https://github.com/{repo}/releases/download/v0.6.0/{manifest["filename"]}'
    try:
        with urllib.request.urlopen(url,timeout=60) as r:data=r.read()
    except urllib.error.HTTPError as exc:
        if exc.code!=404:raise
        headers={'User-Agent':'Relispline-release','Accept':'application/vnd.github+json'}
        if os.environ.get('GH_TOKEN'):headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
        parts=[]
        for item in plan['chunks']:
            request=urllib.request.Request(f'https://api.github.com/repos/{repo}/git/blobs/{item["git_sha"]}',headers=headers)
            with urllib.request.urlopen(request,timeout=60) as r:blob=json.load(r)
            assert blob['encoding']=='base64'
            raw=base64.b64decode(blob['content'])
            assert len(raw)==item['bytes'] and hashlib.sha256(raw).hexdigest()==item['sha256']
            parts.append(raw)
        data=b''.join(parts)
    assert len(data)==manifest['bytes'] and hashlib.sha256(data).hexdigest()==manifest['sha256']
    target=ROOT/'dist'/manifest['filename'];target.parent.mkdir(exist_ok=True);target.write_bytes(data)
    print(json.dumps({'verified_bytes':len(data),'sha256':manifest['sha256']}))


if __name__=='__main__':main()
