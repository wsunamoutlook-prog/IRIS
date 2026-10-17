"""Independent endpoint checks for bounded amplitude-agent campaigns.

No fitting or provider calls. Tolerances declared before campaigns: NLL 1e-8;
histogram-cell sum 1e-12; historical matched-card q0 5e-4. Numerical checks are
not an independent validation of the detector approximation.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import numpy as np
from scipy.stats import poisson, multivariate_normal
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.schemas import digest
from dm_discovery.agent_providers import AgentCard, parse_proposal
from dm_discovery.amplitude_agent import AgentConfig, Ledger, initial_memory, context_for, immutable
from dm_discovery.search import source_fingerprint

ROOT=Path(__file__).resolve().parents[1]


def reference(spec,values):
    means={s.name:np.zeros(len(s.counts)) for s in spec.samples}
    for c in spec.components:
        for s in spec.samples:
            f=c.fractions.get(s.name)
            fraction=1. if f is None else f.offset+sum(v*values[n] for n,v in f.coefficients.items())
            means[s.name]+=values[c.normalization]*fraction*np.array(c.expected_counts[s.name])
    nll=-sum(poisson.logpmf(s.counts,means[s.name]).sum() for s in spec.samples)
    for a,linear in [(spec.auxiliary,False),(spec.linear_auxiliary,True)]:
        if a is None:continue
        predicted=([sum(v*values[n] for n,v in row.items()) for row in a.parameter_coefficients] if linear else
                   [values[n] for n in a.names])
        nll-=multivariate_normal.logpdf(predicted,mean=a.observation,cov=a.covariance)
    return float(nll),means


def review(run,out):
    contract=json.loads((run/'contract.json').read_text());summary=json.loads((run/'summary.json').read_text())
    if summary['status']!='completed' or contract['source_hash']!=source_fingerprint(ROOT):raise ValueError('Incomplete/stale campaign')
    for name,h in contract['evaluation_inputs']['files'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:raise ValueError('Input changed: '+name)
    cfg=AgentConfig.model_validate(contract['config']);ledger=Ledger(run,cfg)
    memory=initial_memory();checks=[];table=[];reconstructed=[]
    for rd in sorted(run.glob('round_*')):
        context=json.loads((rd/'context.json').read_text())
        if context!=context_for(cfg,memory,len(memory['rounds'])+1):raise ValueError('Context not derived from preceding memory')
        saved=json.loads((rd/'memory.json').read_text())
        if saved['previous_memory_hash']!=digest(memory) or saved['memory_hash']!=digest(saved['memory']):raise ValueError('Memory chain failed')
        for name,h in saved['artifacts'].items():
            if digest(json.loads((run/name).read_text()))!=h:raise ValueError('Memory evidence changed')
        p=parse_proposal((rd/'proposal.json').read_text(),context)
        identity=dict(round=p.round,context_hash=digest(context),provider=contract['provider_kind'])
        reply=json.loads(ledger.result_path('provider',digest(identity)).read_text())
        if parse_proposal(reply['value']['text'],context)!=p:raise ValueError('Stored proposal differs from provider reply')
        for i,c in enumerate(p.candidates,1):
            cd=rd/f'candidate_{i:02d}';result=json.loads((cd/'result.json').read_text())
            if result['status']!='conditional_completed':raise ValueError('Campaign contains unsuccessful candidate')
            reconstructed.append(dict(round=p.round,id=c.id,card=c.card.model_dump(mode='json'),
                shape_hash=c.card.shape_identity,rationale=c.rationale,result=result))
            for name in cfg.conditions:
                path=cd/name;spec=ExperimentSpec.model_validate_json((path/'likelihood_spec.json').read_text())
                ns=ExperimentSpec.model_validate_json((path/'null_spec.json').read_text())
                row=json.loads((path/'result.json').read_text());refs={}
                for endpoint,sp in [('null',ns),('best',spec)]:
                    fit=json.loads((path/(endpoint+'_fit.json')).read_text())
                    if not fit['converged'] or fit['kkt_residual']>cfg.kkt_tolerance:raise ArithmeticError('Fit convergence failed')
                    nll,mu=reference(sp,fit['evaluation']['parameter_values'])
                    error=abs(nll-fit['evaluation']['nll'])
                    if error>1e-8:raise ArithmeticError('Independent Poisson/Gaussian NLL failed')
                    checks.append(dict(candidate=c.id,condition=name,endpoint=endpoint,absolute_nll_error=error))
                    refs[endpoint]=nll
                    if endpoint=='null':
                        r,means=reference(spec,fit['evaluation']['parameter_values'])
                        if abs(r-nll)>1e-9 or any(np.max(abs(mu[s]-means[s]))>1e-12 for s in mu):
                            raise ArithmeticError('Shared null differs from candidate null')
                if abs(2*(refs['null']-refs['best'])-row['q0_uncalibrated'])>1e-8:raise ArithmeticError('q0 reconstruction failed')
                table.append(dict(round=p.round,candidate=c.id,form=c.card.form,mass_GeV=c.card.mass_GeV,
                    delta_keV=c.card.delta_keV,neutron_ratio=c.card.neutron_ratio,a0=c.card.a0,a1=c.card.a1,
                    condition=name,q0_uncalibrated=row['q0_uncalibrated'],selected_signal=row['best_selected_signal'],
                    candidate_cell_signal=row['candidate_cell_signal'],other_cell_signal=row['other_cell_signal'],
                    xenon_status=row['xenon']['status'],xenon_table_delta_nll=row['xenon'].get('nll'),
                    xenon_missing_response_bound=row['xenon'].get('omitted_nll_absolute_bound'),
                    above330_selected_fraction=row['above330_selected_fraction']))
        memory=saved['memory']
        if memory['candidates']!=reconstructed:raise ValueError('Memory candidates differ from reconstructed evidence')
    if summary['memory_hash']!=digest(memory) or summary['counters']!=ledger.counters():raise ValueError('Summary/counter reconstruction failed')
    previous=json.loads((ROOT/'benchmarks/amplitude_agent_before_20261011/historical_files.json').read_text())
    for name,h in previous.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:raise ValueError('Historical artifact changed: '+name)
    historical=json.loads((ROOT/'benchmarks/lz_public_conditional_20261011/summary.json').read_text())['results']
    matches=[]
    known={'r1_constant_delta350':dict(form='polynomial',mass_GeV=1000.,delta_keV=350.,neutron_ratio=1.,a0=1.,a1=0.),
           'r2_q2_elastic':dict(form='polynomial',mass_GeV=1000.,delta_keV=0.,neutron_ratio=1.,a0=0.,a1=1.)}
    for r in table:
        for cid,fields in known.items():
            if all(r[k]==v for k,v in fields.items()):
                old=next(o for o in historical if o['candidate']==cid and o['condition']==r['condition'])
                error=abs(old['q0_uncalibrated']-r['q0_uncalibrated'])
                if error>5e-4:raise ArithmeticError('Matched historical conditional score changed')
                matches.append(dict(candidate=r['candidate'],historical=cid,condition=r['condition'],absolute_q0_error=error))
    out.mkdir(parents=True,exist_ok=False)
    with (out/'results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
    immutable(out/'checks.json',dict(status='passed',endpoint_comparisons=len(checks),
        source_hash=source_fingerprint(ROOT),evaluator_version=summary['evaluator_version'],
        inference_tier=summary['inference_tier'],dataset_hash=summary['dataset_hash'],local_pvalue=None,global_pvalue=None,
        maximum_absolute_nll_error=max(c['absolute_nll_error'] for c in checks),nll_tolerance=1e-8,
        reference='Independent SciPy Poisson and multivariate Gaussian distributions',
        historical_q0_tolerance=5e-4,historical_score_matches=matches,
        historical_files_unchanged=len(previous),memory_chain_and_evidence_reconstructed=True,
        ledger_counters=ledger.counters(),independent_detector_validation=False,checks=checks))
    immutable(out/'manifest.json',dict(source_hash=source_fingerprint(ROOT),run=str(run),
        files={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in run.rglob('*') if p.is_file()},
        local_pvalue=None,global_pvalue=None,official_reproduction=False))
    print(json.dumps(json.loads((out/'checks.json').read_text())|{'checks':'omitted'},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();review(ROOT/a.run,ROOT/a.output)
