"""Bounded acquisition of author-linked independent nuclear reference sources."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,requests,zipfile,io

root=Path(__file__).resolve().parents[1]
out=root/'data/nuclear_reference_20260914';out.mkdir(exist_ok=False)
records=[]
def get(url,name,limit=50_000_000):
    started=datetime.now(timezone.utc).isoformat()
    with requests.get(url,stream=True,timeout=(10,30)) as response:
        response.raise_for_status();chunks=[];size=0
        for part in response.iter_content(131072):
            size+=len(part)
            if size>limit:raise ValueError('Finite download bound exceeded')
            chunks.append(part)
        data=b''.join(chunks)
        (out/name).write_bytes(data)
        records.append(dict(url=url,filename=str((out/name).relative_to(root)),retrieved_at=started,
          status=response.status_code,content_type=response.headers.get('Content-Type'),bytes=len(data),
          sha256=hashlib.sha256(data).hexdigest()))
    return data
try:
    commit=json.loads(get('https://api.github.com/repos/ogorton/dmscatter/commits/master','dmscatter_commit.json'))['sha']
    data=get('https://codeload.github.com/ogorton/dmscatter/zip/'+commit,'dmscatter.zip')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist())>250_000_000:raise ValueError('Expanded archive exceeds budget')
        for i in z.infolist():
            p=Path(i.filename)
            if p.is_absolute() or '..' in p.parts or ((i.external_attr>>16)&0o170000)==0o120000:raise ValueError('Unsafe member')
        z.extractall(out/'original')
    manifest=dict(status='downloaded_not_yet_validated',commit=commit,records=records,
      author_repository='https://github.com/ogorton/dmscatter',paper='https://arxiv.org/abs/2209.09187',
      purpose='Independent nuclear response comparison; not an experimental release or automatic production backend')
finally:
    (out/'manifest.json').write_text(json.dumps(locals().get('manifest',dict(status='failed',records=records)),indent=2)+'\n')
print(json.dumps(manifest,indent=2))
