"""Fetch the collaboration-linked alternative public NR likelihood, pinned commit."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,requests,zipfile,io
root=Path(__file__).resolve().parents[1]
out=root/'data/acquisition_round5_xenon';out.mkdir(exist_ok=False)
session=requests.Session();session.headers['User-Agent']='dm-discovery-audit/0.4'
records=[]
def get(url,name):
    response=session.get(url,timeout=(10,35));response.raise_for_status()
    if len(response.content)>100_000_000:raise ValueError('Release exceeds bounded download size')
    (out/name).write_bytes(response.content)
    records.append(dict(url=url,filename=str((out/name).relative_to(root)),retrieved_at=datetime.now(timezone.utc).isoformat(),
      sha256=hashlib.sha256(response.content).hexdigest(),bytes=len(response.content),http_status=response.status_code,
      content_type=response.headers.get('Content-Type')))
    return response
try:
    page=get('https://xenonexperiment.org/public-data/','official_public_data.html')
    assert 'xenon1t_approximate_nuclear_recoil_likelihood' in page.text
    commit=get('https://api.github.com/repos/XENON1T/xenon1t_approximate_nuclear_recoil_likelihood/commits/main','commit.json').json()['sha']
    archive=get('https://codeload.github.com/XENON1T/xenon1t_approximate_nuclear_recoil_likelihood/zip/'+commit,'release.zip')
    with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
        total=sum(i.file_size for i in z.infolist())
        if total>300_000_000:raise ValueError('Expanded release exceeds budget')
        for info in z.infolist():
            p=Path(info.filename)
            if p.is_absolute() or '..' in p.parts or (info.external_attr>>16)&0o170000==0o120000:raise ValueError('Unsafe archive')
        z.extractall(out/'source')
    manifest=dict(status='downloaded_not_yet_validated',commit=commit,records=records,
                  linked_from='https://xenonexperiment.org/public-data/',inference_tier=None)
finally:
    (out/'manifest.json').write_text(json.dumps(locals().get('manifest',dict(status='failed',records=records)),indent=2)+'\n')
print(json.dumps(manifest,indent=2))
