"""Display pending requests to the assistant; never author or submit a proposal."""
from pathlib import Path
import json
BASE=Path(__file__).resolve().parent/'ABC_local10_20261027'
for arm,d in [(a,BASE/a) for a in 'ABC']+[('C1000',BASE/'C1000/C')]:
    if (d/'STOP').exists():continue
    for path in sorted((d/'requests').glob('*.json')):
        if (d/'replies'/path.name).exists():continue
        c=json.loads(path.read_text())['context'];p=c['policy']
        print(arm,path.stem,{k:p[k] for k in ('family','branch','forced_support','suggested_interaction_class')})
        selected=p['forced_support'] if p['forced_support'] is not None else p['suggested_support']
        print('suggested metadata',[{k:r[k] for k in ('id','tensor','max_degree','old_name')} for r in p['allowed'] if r['id'] in selected][:8])
        if arm in ('B','C','C1000'):
            print('top current-arm memory',json.dumps([{k:v for k,v in row.items() if k in ('id','q','parameters','family','branch','status','failure_class')} for row in c.get('parameter_memory',[])[:2]]))
            print('relationships',json.dumps(c.get('relationship_memory',[]))[:1200])
        else:
            print('prior round summaries',[dict(round=r.get('round'),q=(r.get('best_q') or {}).get('q'),
                failures=r.get('failures')) for r in c.get('memory',[])])
