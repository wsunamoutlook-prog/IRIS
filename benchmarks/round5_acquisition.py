"""Bounded official access audit; never interpret an error document as data."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, re, requests

import argparse
p=argparse.ArgumentParser();p.add_argument('--output',default='data/acquisition_round5');args=p.parse_args()
root=Path(__file__).resolve().parents[1]
out=root/args.output
out.mkdir(exist_ok=False)
urls=[
 ('lz_abstract','https://arxiv.org/abs/2609.02823'),
 ('lz_publications','https://lz.lbl.gov/publications/'),
 ('hepdata_record','https://www.hepdata.net/record/182472?format=json'),
 ('hepdata_doi','https://doi.org/10.17182/hepdata.182472.v1'),
 ('portal_paper','https://arxiv.org/pdf/1404.2283'),
 ('scalar_matching','https://arxiv.org/html/1708.02245v2'),
 ('alternative_xenon','https://www.xenonexperiment.org/data/'),
]
rows=[]
for name,url in urls:
 row=dict(name=name,url=url,retrieved_at=datetime.now(timezone.utc).isoformat(),retries=0)
 try:
  r=requests.get(url,timeout=(10,25),headers={'User-Agent':'dm-discovery-source-audit/0.4'})
  body=r.content
  row.update(http_status=r.status_code,final_url=r.url,content_type=r.headers.get('Content-Type'),
             bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
  suffix='.pdf' if body.startswith(b'%PDF') else '.html' if b'<html' in body[:500].lower() or b'<!doctype' in body[:500].lower() else '.txt'
  (out/(name+suffix)).write_bytes(body)
  row['saved_as']=str((out/(name+suffix)).relative_to(root))
  row['role']='source_document' if r.ok and name not in ('hepdata_record','hepdata_doi') else 'access_response_not_validated_data'
  row['hepdata_links']=re.findall(r'https://[^\s"<>]+(?:182472)[^\s"<>]*',r.text) if not body.startswith(b'%PDF') else []
 except requests.RequestException as exc:
  row.update(status='retrieval_failed',error=str(exc))
 rows.append(row)
 (out/'manifest.json').write_text(json.dumps(dict(records=rows,experimental_inference='blocked',
   note='HEPData record and DOI plus official collaboration publication page: at most three access routes, no retries or CAPTCHA bypass. Paper/software are not event data.'),indent=2)+'\n')
 print(name,row.get('http_status'),row.get('bytes'),flush=True)
