"""Bounded acquisition of the paper-linked NEST tag and public LZ inputs."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import io
import json
import requests
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    records=[]
    def save_manifest(extra=None):
        body=dict(records=records,release_identity='paper-linked NEST v2.4.5beta',
                  LZ_event_release_status='not_yet_validated',global_pvalue=None)
        if extra:body.update(extra)
        (out/'manifest.json').write_text(json.dumps(body,indent=2)+'\n')
    def get(url,name,required=False):
        row=dict(url=url,filename=str((out/name).relative_to(ROOT)),retrieved_at=datetime.now(timezone.utc).isoformat(),retries=0)
        data=None
        try:
            with requests.get(url,stream=True,timeout=(10,25)) as r:
                data=bytearray()
                for chunk in r.iter_content(131072):
                    data.extend(chunk)
                    if len(data)>50_000_000:raise ValueError('50MB download limit exceeded')
                data=bytes(data);(out/name).write_bytes(data)
                row.update(http_status=r.status_code,final_url=r.url,content_type=r.headers.get('Content-Type'),
                           bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                           role='unvalidated_payload' if r.ok else 'access_response_not_data')
                if not r.ok:data=None
        except (requests.RequestException,ValueError) as error:
            row.update(status='retrieval_failed',error=str(error))
        records.append(row);save_manifest()
        print(name,row.get('http_status',row.get('status')),flush=True)
        if required and data is None:raise RuntimeError('Required public source not acquired: '+url)
        return data
    # Three finite official LZ routes, no repeated challenge or credential bypass.
    for url,name in [('https://lz.lbl.gov/publications/','lz_publications.html'),
                     ('https://www.hepdata.net/record/182472?format=json','hepdata_record.response'),
                     ('https://doi.org/10.17182/hepdata.182472.v1','hepdata_doi.response')]:
        get(url,name)
    commit=json.loads(get('https://api.github.com/repos/NESTCollaboration/nest/commits/v2.4.5beta','nest_tag_commit.json',True))['sha']
    archive=get(f'https://codeload.github.com/NESTCollaboration/nest/zip/{commit}','nest_source.zip',True)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        if sum(i.file_size for i in z.infolist())>250_000_000:raise ValueError('250MB expansion limit')
        for i in z.infolist():
            path=Path(i.filename)
            if path.is_absolute() or '..' in path.parts or ((i.external_attr>>16)&0o170000)==0o120000:
                raise ValueError('Unsafe archive member')
        z.extractall(out/'original')
    save_manifest(dict(nest_commit=commit,nest_source_status='acquired_not_yet_built',
        source_url='https://github.com/NESTCollaboration/nest/releases/tag/v2.4.5beta'))


if __name__=='__main__':main()
