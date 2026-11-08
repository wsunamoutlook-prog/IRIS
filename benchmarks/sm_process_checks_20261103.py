"""Bounded SM fixed controls with real inputs, no API or parameter search."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import argparse,json,time
from pathlib import Path
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.joint_search import JointLedger,runtime_config,immutable
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.sm_competition import Choice
from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
from cluster.a_agent_structure import config

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--checks',type=Path,required=True);a=p.parse_args()
    source=source_fingerprint(ROOT)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    assert validation['status']=='passed' and validation['source_hash']==source
    for sub in ['matching','poles','fixed_forward']:
        row=json.loads((a.checks/sub/'summary.json').read_text())
        assert row['status']=='passed' and row['source_hash']==source
    a.output.mkdir(parents=True,exist_ok=False)
    cfg=runtime_config(config(1,1,sm_competition=True)).model_copy(update={
        'max_de_calls':6,'max_physics_calls':5,'max_profile_calls':12,
        'max_total_reserved_evaluations':60000})
    ledger=JointLedger(a.output,cfg);e=SMCompetitionEvaluator(ROOT,cfg,ledger)
    immutable(a.output/'contract.json',e.contract)
    cases=[dict(channel='neutron_xe_elastic',energies_MeV=[10.],weights=[1.]),
           dict(channel='neutron_xe_elastic',energies_MeV=[8.,14.],weights=[.3,.7]),
           dict(channel='neutrino_xe_vector'),dict(channel='gamma_e_compton'),dict(channel='neutrino_e_elastic')]
    rows=[]
    for i,card in enumerate(cases):
        focus='neutron' if card['channel'].startswith('neutron_') else 'ordinary_ER' if card['channel']=='gamma_e_compton' else 'neutrino'
        choice=Choice(kind='sm_process',scenario='reference',focus=focus,process=card,
            rationale='Fixed implementation control; not selected for anomaly fit',
            companion_prediction='Science/prompt/delayed and disjoint controls together',required_inputs=[])
        print(json.dumps(dict(stage='start',case=i,channel=card['channel'],utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))),flush=True)
        result=ledger.perform('point',dict(fixed_case=i,process=card),lambda:e.process(choice))['value']
        immutable(a.output/f'case_{i}.json',result)
        assert result['q'] is None and result['reward'] is None and result['global_pvalue'] is None
        assert result['physical_exclusion'] is False
        if i<3:
            assert result['status']=='scored',result
            assert result['fit_parameters']['signal_strength']==0
            d=result['diagnostics'];assert d['independent_nll_error']<1e-8
            assert {k:v['observed'] for k,v in d['samples'].items()}==dict(science=1710,prompt=66,delayed=55,AC_UDT=3,MSSI_disjoint=25)
            rows.append(dict(case=i,process=card,status=result['status'],nll=d['nll'],samples=d['samples'],
                auxiliary_nll=d['auxiliary_nll'],component_counts=d['component_selected_counts'],q=None,reward=None,
                fit_hash=result['fit_hash'],kernel_audit=result['kernel_audit']))
        else:
            assert result['status']=='not_evaluable' and result['capability_gap']
            rows.append(dict(case=i,process=card,status=result['status'],capability_gap=result['capability_gap'],q=None,reward=None))
        if i==0:
            before=ledger._counts.copy()
            cached=ledger.perform('point',dict(fixed_case='repeat_0',process=card),lambda:e.process(choice))['value']
            assert cached==result and ledger._counts['physics']==before['physics']
            assert ledger._counts['profile']==before['profile'] and ledger._counts['point']==before['point']+1
        print(json.dumps(dict(stage='passed',case=i,status=result['status'],nll=result.get('diagnostics',{}).get('nll'))),flush=True)
    restored=JointLedger(a.output,cfg)
    assert restored.reserved.keys()==restored.completed.keys()
    assert restored._counts['point']==6 and restored._counts['physics']==5
    assert source_fingerprint(ROOT)==source
    summary=dict(status='passed',source_hash=source,evaluator_version=EVALUATOR_VERSION,
        dataset_hash=e.contract['dataset_hash'],contract_hash=digest(e.contract),rows=rows,
        counts=restored._counts,benchmark_hash=digest(Path(__file__).read_text()),
        external_api_calls=0,cluster_submissions=0,inference_tier='approximate_recast',global_pvalue=None,
        scope='Three fixed conditional NR process fits, two correctly blocked ER channels, one charged cached repeat. No parameter search or SM/DM significance.')
    immutable(a.output/'summary.json',summary)


if __name__=='__main__':main()
