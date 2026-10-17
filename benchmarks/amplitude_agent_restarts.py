"""Different-start numerical check of one preserved candidate; no new search.

Predeclared tolerances: endpoint NLL 1e-8 versus independent SciPy; restart NLL
change <=5e-5; KKT <=5e-5. Six logical profiles, each <=3*1800 objective calls.
Different initial values do not constitute independent data/physics validation.
"""
from pathlib import Path
import argparse
import json
import hashlib
import numpy as np
from amplitude_agent_review import reference
from dm_discovery.amplitude_agent import AgentConfig, Ledger, immutable
from dm_discovery.amplitude_lz_evaluator import verified_inputs
from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.schemas import digest
from dm_discovery import EVALUATOR_VERSION

ROOT=Path(__file__).resolve().parents[1]


def run(campaign,candidate,out):
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=source_fingerprint(ROOT):raise ValueError('Validate current source first')
    cfg=AgentConfig(analysis_id='different-start-check',max_profile_calls=18,max_total_reserved_evaluations=32400)
    inputs=verified_inputs(ROOT)
    records=[]
    for rd in sorted(campaign.glob('round_*')):
        p=json.loads((rd/'proposal.json').read_text())
        for i,c in enumerate(p['candidates'],1):
            if c['id']==candidate:records.append(rd/f'candidate_{i:02d}')
    if len(records)!=1:raise ValueError('Candidate must occur exactly once')
    cd=records[0]
    # The experiment, response and amplitude formulas must be unchanged from
    # the preserved run even if the control-plane accounting was improved.
    old=json.loads((campaign/'source_snapshot_manifest.json').read_text())['files']
    for name in ['experiment_likelihood.py','lz_conditional.py','amplitude_observables.py','physics.py']:
        relative='src/dm_discovery/'+name
        if hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()!=old[relative]:raise ValueError('Physical/likelihood implementation changed')
    out.mkdir(parents=True,exist_ok=False);snapshot_sources(ROOT,out)
    immutable(out/'contract.json',dict(source_hash=source_fingerprint(ROOT),candidate=candidate,
        evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',dataset_hash=inputs['dataset_hash'],
        validation=validation,inputs=inputs,profile_budget=cfg.model_dump(mode='json'),
        evidence={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in cd.rglob('*.json')},
        nll_tolerance=1e-8,restart_nll_tolerance=5e-5,global_pvalue=None))
    ledger=Ledger(out,cfg);rows=[]
    for condition in cfg.conditions:
        path=cd/condition
        for endpoint in ['null','best']:
            sp=path/('null_spec.json' if endpoint=='null' else 'likelihood_spec.json')
            spec=ExperimentSpec.model_validate_json(sp.read_text())
            original=json.loads((path/(endpoint+'_fit.json')).read_text())
            d=spec.model_dump(mode='python')
            for p in d['parameters']:
                if p['role']=='background':p['initial']=float(np.clip(.65*p['initial']+.2,p['lower'],p['upper']))
                elif p['role']=='signal':p['initial']=min(8.,p['upper']/2)
            changed=ExperimentSpec.model_validate(d)
            fixed={'signal_strength':0.} if endpoint=='null' else {}
            result=None
            for attempt in range(1,4):
                identity=dict(condition=condition,endpoint=endpoint,attempt=attempt,spec=digest(changed.model_dump(mode='json')))
                job=ledger.perform('profile',identity,lambda:ExperimentLikelihood(changed).profile(fixed,
                    max_evaluations=1800,max_iterations=600,gradient_tolerance=5e-5),units=1800)
                if job['status']!='returned':raise ArithmeticError('Profile failed')
                result=job['value']
                if result['converged']:break
                d=changed.model_dump(mode='python')
                if result.get('evaluation'):
                    for p in d['parameters']:p['initial']=result['evaluation']['parameter_values'][p['name']]
                changed=ExperimentSpec.model_validate(d)
            if not result['converged']:raise ArithmeticError('Different-start profile did not converge')
            ref,_=reference(spec,result['evaluation']['parameter_values'])
            error=abs(ref-result['evaluation']['nll']);difference=ref-original['evaluation']['nll']
            if error>1e-8 or abs(difference)>5e-5:raise ArithmeticError('Different-start endpoint changed')
            rows.append(dict(condition=condition,endpoint=endpoint,independent_nll_error=error,
                restart_minus_original_nll=difference,kkt=result['kkt_residual']))
    immutable(out/'checks.json',dict(status='passed',profiles=len(rows),rows=rows,counters=ledger.counters(),
        source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        inference_tier='approximate_recast',dataset_hash=inputs['dataset_hash'],local_pvalue=None,global_pvalue=None,
        max_independent_nll_error=max(r['independent_nll_error'] for r in rows),
        max_restart_absolute_nll_change=max(abs(r['restart_minus_original_nll']) for r in rows),
        numerical_stability_only=True,independent_experimental_validation=False))
    print(json.dumps(json.loads((out/'checks.json').read_text()),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--candidate',required=True)
    p.add_argument('--output',required=True);a=p.parse_args()
    run(ROOT/a.run,a.candidate,ROOT/a.output)
