"""Bounded public-input acquisition; no remote code execution or credential use."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.request

URLS = {
 "LZ_metadata.json":"https://www.hepdata.net/record/182472?format=json",
 "LZ_v1_yaml.tar.gz":"https://www.hepdata.net/download/submission/182472/1/yaml",
 "CMS_metadata.json":"https://www.hepdata.net/record/ins1894408?format=json",
 "CMS_v1_yaml.tar.gz":"https://www.hepdata.net/download/submission/ins1894408/1/yaml",
 "CMS_official.html":"https://cms-results.web.cern.ch/cms-results/public-results/publications/EXO-20-004/",
 "MA5_database.html":"https://madanalysis.irmp.ucl.ac.be/wiki/PhysicsAnalysisDatabase",
 "Fermi_paper.html":"https://arxiv.org/html/2311.04982v1",
 "HESS_paper.html":"https://arxiv.org/html/2608.07234v1",
 "ATLAS_paper.html":"https://arxiv.org/html/2603.08315v2",
}
FOLLOWUP = {
 "ATLAS_auxiliary.html":"https://atlas.web.cern.ch/Atlas/GROUPS/PHYSICS/PAPERS/HMBS-2024-66/",
 "MA5_public_database.html":"https://cp3.irmp.ucl.ac.be/projects/madanalysis/wiki/PublicAnalysisDatabase",
 "MA5_CMS_dataverse.json":"https://dataverse.uclouvain.be/api/datasets/:persistentId/?persistentId=doi:10.14428/DVN/IRF7ZL",
 "MA5_combination_paper.html":"https://arxiv.org/html/2206.14870v2",
 "CMS_numeric_metadata.json":"https://www.hepdata.net/record/106115?format=json",
}

def acquire(out, name, url):
    entry=dict(name=name,url=url)
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"AImplitude-research-data-audit/0.6"})
        with urllib.request.urlopen(req,timeout=25) as response:
            data=response.read(12_000_001)
            if len(data)>12_000_000: raise ValueError("Resource exceeds 12 MB acquisition budget")
            entry.update(content_type=response.headers.get('Content-Type'),final_url=response.url)
        (out/name).write_bytes(data)
        entry.update(status="downloaded",bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
    except Exception as e:
        entry.update(status="access_failed_not_evidence_of_nonrelease",error=str(e))
    return entry

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--followup',action='store_true');a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(acquire,out,n,u) for n,u in (FOLLOWUP if a.followup else URLS).items()]
        records=[f.result() for f in futures]
    result=dict(checked_at_utc=datetime.now(timezone.utc).isoformat(),files=records,
                interpretation="Acquisition only, no likelihood/scoring assertion")
    (out/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
