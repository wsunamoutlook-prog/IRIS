"""Read-only search inspection with a disposable derived progress cache."""
import json
from collections import Counter
from pathlib import Path
import sys

p=Path(sys.argv[1]);log=p/'work.jsonl';cache=p/'progress_cache.json'
d=json.loads(cache.read_text()) if cache.exists() else dict(offset=0,counts={},outcomes={},best_q=None,best_reward=None)
c=Counter(d['counts']);outcomes=Counter(d['outcomes'])
if log.exists():
    with log.open() as f:
        f.seek(d['offset'])
        while True:
            position=f.tell();line=f.readline()
            if not line or not line.endswith('\n'):
                d['offset']=position;break
            r=json.loads(line);c[r['event']+'_'+r['kind']]+=1
            if r['event']=='completed' and r['kind']=='de':
                w=json.loads((p/'work/de'/(r['key']+'.json')).read_text());v=w.get('value',{})
                outcomes[v.get('status','transport_failure')]+=1
                if v.get('status')=='scored':
                    for key in ('q','reward'):
                        target='best_'+key
                        if d[target] is None or v[key]>d[target][key]:
                            d[target]={k:v[k] for k in ('q','reward')}
                            d[target].update(mass_GeV=v['card']['mass_GeV'],delta_keV=v['card']['delta_keV'])
d.update(counts=dict(c),outcomes=dict(outcomes),finished_tasks=len(list((p/'rounds').glob('*.json'))))
cache.write_text(json.dumps(d)+'\n')
print(json.dumps({k:v for k,v in d.items() if k!='offset'}))
