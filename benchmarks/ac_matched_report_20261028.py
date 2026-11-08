"""Accounting and Poisson/auxiliary decomposition for the paired diagnostic."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from collections import Counter
import argparse,csv,json,hashlib
import numpy as np
from benchmarks.ac_matched_20261028 import ROOT,BASE,config,manifest,setup_item
from dm_discovery import joint_search as js
from dm_discovery.three_spin_policy import catalog,materialize_point
from dm_discovery.joint_policy import ParameterPoint
from dm_discovery.schemas import digest


def full_result(directory,point):
    idx=int(point['id'].split('_p')[1])
    entries=[json.loads(s) for s in (directory/'work.jsonl').read_text().splitlines()]
    entry=next(e for e in entries if e['event']=='reserved' and e['kind'] in ('de','point')
        and e['identity']['round']==point['round'] and e['identity']['index']==idx)
    return json.loads((directory/'work'/entry['kind']/(entry['key']+'.json')).read_text())['value']


def collect():
    arms={};rows=[];contracts=[];initial_comparison=[]
    for arm in ('A','C'):
        d=BASE/arm;s=json.loads((d/'summary.json').read_text());contract=json.loads((d/'contract.json').read_text())
        assert s['status']=='completed' and s['attempts']==600 and s['external_api_calls']==0
        contracts.append(contract)
        points=[v for p in sorted((d/'points').glob('*.json')) for v in json.loads(p.read_text())]
        assert len(points)==600
        errors=[];gate_norms=[]
        for p in points:
            if p['status']!='scored':assert p['q'] is None and p['reward'] is None;continue
            f=p['result']['fit_feedback_summary'];errors.append(abs(p['q']-f['q_bins']-f['q_aux']))
            gate=p['result']['unitarity_summary'];assert gate['status']=='passed_tested_hard_gate' and gate['limit']==.5
            gate_norms.append(gate['measured_norm']);assert gate['measured_norm']<=.5*(1+1e-10)
        assert max(errors,default=0)<1e-7
        ranking=sorted((p for p in points if p['status']=='scored'),key=lambda p:p['q'],reverse=True)
        js.immutable(d/'ranking_by_q.json',ranking)
        best=ranking[0];full=full_result(d,best);js.immutable(d/'best_q_full_result.json',full)
        for spec in manifest()['structures']:
            pp=[p for p in points if p['round']==spec['round']];b=js.winner(pp,'q');fb={} if b is None else b['result']['fit_feedback_summary']
            samples={p['name']:p['totals']['delta_q'] for p in fb.get('samples',[])}
            rows.append(dict(arm=arm,round=spec['round'],spin=spec['family'],branch=spec['branch'],structures='+'.join(spec['names']),K=spec['K'],
                attempts=len(pp),scored=sum(p['status']=='scored' for p in pp),q=None if b is None else b['q'],
                q_bins=fb.get('q_bins'),q_aux=fb.get('q_aux'),q_science=samples.get('science'),
                q_control=sum(v for k,v in samples.items() if k!='science') if b else None,
                best_initial_q=max((p['q'] for p in pp[:25] if p['q'] is not None),default=None),
                best_id=None if b is None else b['id'],mass_GeV=None if b is None else b['parameters']['mass_GeV'],delta_keV=None if b is None else b['delta_keV']))
        arms[arm]=dict(best=best,outcomes=s['outcomes'],max_q_reconstruction_error=max(errors,default=0),
            maximum_scored_partial_wave_norm=max(gate_norms,default=None),work=s['work'],
            failure_codes=dict(Counter((p['result'].get('failure') or {}).get('code',p['status']) for p in points if p['status']!='scored')))
    assert digest(contracts[0]['experiment'])==digest(contracts[1]['experiment'])
    assert contracts[0]['source_hash']==contracts[1]['source_hash']
    for r in range(1,7):
        a=json.loads((BASE/'A/prefix'/f'{r:04d}.json').read_text());c=json.loads((BASE/'C/prefix'/f'{r:04d}.json').read_text())
        xerr=float(np.max(np.abs(np.array([p['coordinate_values'] for p in a])-np.array([p['coordinate_values'] for p in c]))))
        both=[(x,y) for x,y in zip(a,c) if x['q'] is not None and y['q'] is not None]
        initial_comparison.append(dict(round=r,maximum_coordinate_roundoff=xerr,status_mismatches=sum(x['status']!=y['status'] for x,y in zip(a,c)),
            maximum_q_difference=max((abs(x['q']-y['q']) for x,y in both),default=None)))
        assert xerr<1e-13
    before=json.loads((BASE/'before/source_file_hashes.json').read_text());changed=[]
    for p,h in before.items():
        if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h:changed.append(p)
    assert changed==['src/dm_discovery/three_spin_policy.py'] or set(changed)=={'src/dm_discovery/three_spin_policy.py'}
    report=dict(status='passed_accounting',rows=rows,arms=arms,initial_comparison=initial_comparison,
        source_hash=contracts[0]['source_hash'],evaluator_version=contracts[0]['evaluator_version'],experiment=contracts[0]['experiment'],
        changed_source_modules=changed,physics_source_bytes_unchanged=True,attempts=1200,external_api_calls=0,
        inference_tier='approximate_recast',global_pvalue=None,
        limitations=['Six selected contact supports; one seed, 100 points each. No statistical algorithm-superiority claim.',
            'Current-chat assistant C, no paid API, not blinded. C sees its own common-prefix results before proposing.',
            'Same nominal initial points; DE normalization may introduce ulp-scale coordinate roundoff.',
            'q_aux is likelihood constraint relief, not complexity penalty or event-only evidence.',
            'Conditional response/background model remains unchanged and approximate.'])
    js.immutable(BASE/'comparison.json',report)
    with (BASE/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps(dict(rows=rows,initial_comparison=initial_comparison,outcomes={a:v['outcomes'] for a,v in arms.items()}),indent=2))


def recheck(arm):
    d=BASE/arm;best=json.loads((d/'ranking_by_q.json').read_text())[0];original=json.loads((d/'best_q_full_result.json').read_text())
    ctx=json.loads((d/'contexts'/f'{best["round"]:04d}.json').read_text())
    item=materialize_point(ParameterPoint.model_validate(best['parameters']),ctx,f'recheck_{arm}','Fixed winner repeatability only')
    out=BASE/'rechecks'/arm;out.mkdir(parents=True,exist_ok=False)
    from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
    runtime=js.runtime_config(config(arm));ledger=js.JointLedger(out,runtime);e=ThreeSpinEvaluator(ROOT,runtime,ledger)
    assert digest(e.contract)==digest(json.loads((d/'contract.json').read_text())['experiment'])
    result=e.evaluate(item,item.card());js.immutable(out/'full_result.json',result)
    assert result['status']=='scored'
    errors={key:abs(result['fit_feedback_summary'][key]-original['fit_feedback_summary'][key]) for key in ('q','q_bins','q_aux')}
    count_error=abs(result['selected_signal_count']-original['selected_signal_count'])
    assert max(errors.values())<1e-6 and count_error<1e-6*max(1.,original['selected_signal_count'])
    js.immutable(out/'summary.json',dict(status='passed',arm=arm,errors=errors,count_error=count_error,
        tolerance=1e-6,source_hash=js.source_fingerprint(ROOT),dataset_hash=e.contract['dataset_hash'],
        inference_tier='approximate_recast',global_pvalue=None,points_outside_search_budget=1))
    print(json.dumps(dict(arm=arm,errors=errors,count_error=count_error)))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--recheck',choices=['A','C']);a=p.parse_args()
    recheck(a.recheck) if a.recheck else collect()
