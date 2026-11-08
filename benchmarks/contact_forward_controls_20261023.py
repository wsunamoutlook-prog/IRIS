"""Fixed models, independent-start bridge equality, and new-tensor forward gate.

No API, no optimizer search over amplitude parameters, no historical winner.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[k]='1'
import argparse,json
from pathlib import Path
from dm_discovery.contact_search import load_inventory,DATA,BG,save
from dm_discovery.bootstrap_adapter import BootstrapNuclearEvaluator
from dm_discovery.contact_adapter import ContactNuclearEvaluator,PairedContactEvaluator
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.f_grammar import FCandidate,FBlock
from dm_discovery.f_matching import term
from dm_discovery.search import source_fingerprint
from dm_discovery.fit_feedback import provider_view
from dm_discovery.parallel_de import ParallelDEPool

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--inventory',type=Path,required=True);a=p.parse_args()
    source=source_fingerprint(ROOT);v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    assert v['status']=='passed' and v['source_hash']==source
    inventory=load_inventory(a.inventory,source);a.output.mkdir(parents=True,exist_ok=False)
    cfg=UnifiedConfig(analysis_id='contact_fixed_controls',max_physics_calls=30,max_profile_calls=200,
        max_total_reserved_evaluations=1000000,de_workers=8,de_updating='deferred')
    card=FCandidate(name='fixed_SS',mass_GeV=1000.,delta_keV=100.,blocks=(FBlock(contact=term('SS')),))
    item=UnifiedCandidate(id='old9_control',family='fermion',amplitude_json=card.model_dump_json(),rationale='Fixed bridge equality control; not fitted amplitude or historical winner')
    controls=[]
    for label,cls in (('native',UnifiedEvaluator),('old',BootstrapNuclearEvaluator),('expanded',ContactNuclearEvaluator)):
        d=a.output/label;d.mkdir();ledger=WorkLedger(d,cfg);ev=cls(ROOT,cfg,ledger)
        assert ev.contract['dataset_hash']==DATA and ev.contract['background_hash']==BG
        r=ev.evaluate(item,card);save(d/'result.json',r)
        assert r['status']=='scored',(label,r)
        controls.append(dict(label=label,q=r['q'],count=r['reference_selected_count'] if 'reference_selected_count' in r else r['forward']['reference_selected_count'],
            selected_signal_count=r['selected_signal_count'],counters=ledger.counters()))
        print(json.dumps(dict(stage='bridge_control',label=label,q=r['q'])),flush=True)
    assert max(r['q'] for r in controls)-min(r['q'] for r in controls)<1e-5
    # Try a declared deterministic ordering, preserving all failed checks. A
    # nuclear match alone does not guarantee full current/uniarity integration.
    d=a.output/'new_tensors';d.mkdir();ledger=WorkLedger(d,cfg);ev=PairedContactEvaluator(ROOT,cfg,ledger);new=[]
    available=[r for r in inventory if not r['old_name'] and 'endo' in r['pilot_branches']]
    with ParallelDEPool(ROOT,cfg,ledger,ev) as pool:
        for index,row in enumerate(available[:8]):
            c=card.model_copy(update={'name':'new_control','blocks':(FBlock(contact=row['tensor']),)})
            i=UnifiedCandidate(id=f'expanded_control{index}',family='fermion',amplitude_json=c.model_dump_json(),rationale='New tensor fixed forward control')
            r=pool.evaluate(i,[[]],index+1,0)[0]
            save(d/(row['id']+'.json'),r)
            value=r.get('value',{});new.append(dict(id=row['id'],status=value.get('status',r['status']),q=value.get('q'),
                reason=value.get('reason'),failure=value.get('failure')))
            print(json.dumps(dict(stage='new_forward_control',**new[-1])),flush=True)
            if value.get('status')=='scored':
                # All 2D bin feedback must fit in a real provider context.
                saved=json.loads((d/value['fit_feedback_ref']['path']).read_text())['value']['fit_feedback']
                view=provider_view(saved);assert len(json.dumps(view,separators=(',',':')).encode())<240000
                break
    status='passed' if any(r['status']=='scored' for r in new) else 'new_forward_scope_unresolved'
    result=dict(status=status,source_hash=source,dataset_hash=DATA,background_hash=BG,inference_tier='approximate_recast',
        global_pvalue=None,real_api_calls=0,amplitude_searches=0,controls=controls,new_controls=new,
        equality_tolerance_q=1e-5,finite_scope_only=True)
    save(a.output/'summary.json',result)
    if status!='passed':raise SystemExit(1)


if __name__=='__main__':main()
