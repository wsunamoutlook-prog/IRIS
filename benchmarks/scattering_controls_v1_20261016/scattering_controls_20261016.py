"""Current-source fixed historical A14 control in three nuclear assumptions."""
import argparse,json,shutil
from pathlib import Path
from scattering_search_20261016 import Search,ROOT
from dm_discovery.fermion_space import FermionSpace
from dm_discovery.complete_nuclear import Forward
from dm_discovery.f_nuclear import write,sha

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    r=Search(a.output,'extended');source=ROOT/'benchmarks/spin_zero_study_v1_20261015/review/summary.json'
    old=json.loads(source.read_text())['historical_A14'];card=FermionSpace.model_validate(old['candidate'])
    write(r.out/'control_protocol.json',dict(runner_sha256=sha(Path(__file__)),parent_sha256=sha(source),
        fixed_mass_GeV=card.mass_GeV,fixed_delta_keV=card.delta_keV,old_q=old['q'],DE_calls=0,
        scope='Fixed amplitude shape; refit normalization and same frozen nuisance for each nuclear assumption'))
    rows=[]
    for nuclear in ('legacy','gcn','jj55'):
        r.mode='legacy' if nuclear=='legacy' else 'extended'
        if nuclear=='jj55':r.complete_forward=Forward(ROOT,ROOT/'benchmarks/complete_nuclear_jj55_v1_20261016')
        b=r.final_checked(card,.5,nuclear)
        rows.append(dict(nuclear=nuclear,result=b));write(r.out/'results.json',rows)
        print(json.dumps(dict(nuclear=nuclear,status=b['status'],q=b.get('q'),reason=b.get('reason'))),flush=True)
    write(r.out/'summary.json',dict(r.metadata,status='passed' if all(x['result']['status']=='scored' for x in rows) else 'unresolved',
        DE_calls=0,full_audits=r.audits,profile_starts=r.profiles,real_API_calls=0,toys=0))
    shutil.copy2(Path(__file__),r.out/Path(__file__).name)
