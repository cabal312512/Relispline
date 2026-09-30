"""Fetch checksum-pinned evidence for the authorized GitHub release workflow.

The first publication transfers untracked Git blobs; subsequent reproduction can
download the release asset directly. No credentials are stored in repository files.
"""
import base64,hashlib,json,os,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    manifest=json.loads((ROOT/'research/evidence-manifest.json').read_text())
    plan=json.loads((ROOT/'research/release-assets.json').read_text())
    repo=os.environ.get('GITHUB_REPOSITORY','cabal312512/Relispline')
    headers={'User-Agent':'Relispline-release','Accept':'application/vnd.github+json'}
    token=os.environ.get('GH_TOKEN')
    if token:headers['Authorization']='Bearer '+token
    dest=ROOT/'dist'/manifest['filename'];dest.parent.mkdir(exist_ok=True)
    url=f'https://github.com/{repo}/releases/download/v0.5.0/{manifest["filename"]}'
    try:
        # Public release download: do not send an API token to redirected asset hosts.
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Relispline-release'}),timeout=60) as r:data=r.read()
    except urllib.error.HTTPError as e:
        if e.code!=404:raise
        chunks=[]
        for item in plan['chunks']:
            req=urllib.request.Request(f'https://api.github.com/repos/{repo}/git/blobs/{item["git_sha"]}',headers=headers)
            with urllib.request.urlopen(req,timeout=60) as r:blob=json.load(r)
            assert blob['encoding']=='base64'
            b=base64.b64decode(blob['content']);assert len(b)==item['bytes'] and hashlib.sha256(b).hexdigest()==item['sha256']
            chunks.append(b)
        data=b''.join(chunks)
    assert len(data)==manifest['bytes'] and hashlib.sha256(data).hexdigest()==manifest['sha256']
    dest.write_bytes(data)
    print(f'Verified evidence: {len(data)} bytes.')
if __name__=='__main__':main()
