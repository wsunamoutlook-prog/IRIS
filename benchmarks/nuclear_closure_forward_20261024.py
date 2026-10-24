"""Fixed-card old/new nuclear comparison; no DE, provider, or new data."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import argparse,json,gc,time
from pathlib import Path
import numpy as np
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_agent import compact
from dm_discovery.f_grammar import FCandidate,FBlock
from dm_discovery.f_matching import term
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm
from dm_discovery.spin_one import VectorSpace,VectorTerm
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

ROOT=Path(__file__).resolve().parents[1]
def save(p,d):p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output;out.mkdir(parents=True,exist_ok=False)
    raw=json.loads((ROOT/'benchmarks/nuclear_closure_20261024/forward_cards.json').read_text())
    cards={f'fermion_O{k}_endo':('fermion',FCandidate.model_validate(v)) for k,v in raw.items()}
    cards['fermion_O3_elastic']=('fermion',FCandidate.model_validate(raw['3']).model_copy(update={'delta_keV':0.}))
    cards['fermion_O12_exo']=('fermion',FCandidate.model_validate(raw['12']).model_copy(update={'delta_keV':-100.}))
    cards['fermion_SS']=('fermion',FCandidate(name='SS_control',mass_GeV=1000,delta_keV=-800,blocks=(FBlock(contact=term('SS')),)))
    cards['scalar_S']=('scalar',ScalarSpace(name='scalar_control',mass_GeV=1000,delta_keV=365,species='complex_transition',terms=(ScalarTerm(direction='S'),)))
    cards['vector_IS']=('vector',VectorSpace(name='vector_control',mass_GeV=1000,delta_keV=365,species='complex_transition',terms=(VectorTerm(tensor='I',direction='S'),)))
    save(out/'protocol.json',dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        inference_tier='approximate_recast',global_pvalue=None,DE_points=0,API_calls=0,
        fixed_candidates={k:dict(family=f,card=c.model_dump(mode='json')) for k,(f,c) in cards.items()},
        purpose='Compare frozen fixed cards; not a new optimum or search quality comparison'))
    records=[];contracts={}
    for policy in ('legacy_hybrid','consistent_gcn_contacts'):
        folder=out/policy;folder.mkdir();cfg=UnifiedConfig(analysis_id='nuclear_fixed_'+policy,nuclear_response=policy,max_profile_calls=100)
        ledger=WorkLedger(folder,cfg);ev=UnifiedEvaluator(ROOT,cfg,ledger);contracts[policy]=ev.contract
        for name,(family,card) in cards.items():
            start=time.monotonic();item=UnifiedCandidate(id=name,family=family,amplitude_json=card.model_dump_json(),rationale='Fixed physical control')
            row=ev.evaluate(item,card)
            record=dict(case=name,policy=policy,seconds=time.monotonic()-start,result=compact(row),forward=row.get('forward'),matching=row.get('matching'))
            save(folder/(name+'.json'),record);records.append(record)
            print(policy,name,row['status'],row.get('q'),row.get('reason',''),flush=True)
        save(folder/'counters.json',ledger.counters())
        del ev,ledger;gc.collect()
    keys=('dataset_hash','event_hash','background_hash','kernel_hash','auxiliary_and_template_hash')
    frozen={k:contracts['legacy_hybrid'][k]==contracts['consistent_gcn_contacts'][k] for k in keys}
    if not all(frozen.values()):raise RuntimeError('Frozen experimental inputs changed')
    save(out/'contracts.json',contracts)
    save(out/'summary.json',dict(status='completed_fixed_controls',unchanged=frozen,
        inference_tier='approximate_recast',global_pvalue=None,API_calls=0,DE_points=0,
        rows=[dict(case=r['case'],policy=r['policy'],status=r['result']['status'],q=r['result'].get('q'),reason=r['result'].get('reason')) for r in records]))

if __name__=='__main__':main()
