"""Local 20-attempt policy check and separately labelled historical controls."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import time
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate
from dm_discovery.unified_agent import run,optimize
from dm_discovery.unified_campaign import drive
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_preflight import preflight

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'benchmarks/three_spin_cpl20_check_20261023'
CFG=ROOT/'configs/three_spin_cpl20_check_20261023.json'
HIST=ROOT/'benchmarks/search_design_audit_20261022/fixed_replay'
DATA='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e'
BG='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d'

def save(p,d):
    p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')

def freeze(cfg):
    source=source_fingerprint(ROOT)
    v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    assert v['status']=='passed' and v['source_hash']==source
    OUT.mkdir(exist_ok=True)
    protocol=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,
        config=cfg.model_dump(mode='json'),dataset_hash=DATA,background_hash=BG,
        inference_tier='approximate_recast',global_pvalue=None,real_api_calls=0,
        historical_q_absolute_tolerance=1e-4,
        scope='20 fresh policy attempts, mock transport, empirical reward adaptation; separate historical diagnostics; no live LLM reasoning')
    p=OUT/'protocol.json'
    if p.exists():assert json.loads(p.read_text())==protocol
    else:save(p,protocol)
    return source

def screen(cfg):
    target=OUT/'screen';assert not target.exists()
    p=preflight(ROOT,cfg);save(OUT/'preflight.json',p)
    assert p['status']=='ready_for_declared_offline_checks',p
    t=time.monotonic();progress=drive(ROOT,cfg,target,rounds_this_job=20,max_seconds=14400)
    save(OUT/'screen_elapsed.json',dict(seconds=time.monotonic()-t,progress=progress))
    s=json.loads((target/'summary.json').read_text())
    assert s['status']=='completed' and s['rounds_completed']==20,s['status']
    assert s['counters']['real_api_calls']==0 and s['counters']['unresolved']==0
    resumed=run(ROOT,cfg,target,resume=True)
    assert resumed['memory']==s['memory'] and resumed['counters']==s['counters']
    save(OUT/'completed_resume_check.json',dict(status='passed',memory_identical=True,counters_identical=True))
    audit(cfg)

def resume_screen(cfg):
    """Resume the same 20-attempt contract after a round-boundary environment stop."""
    target=OUT/'screen';assert (target/'contract.json').exists()
    before=json.loads((target/'summary.json').read_text())
    t=time.monotonic();progress=drive(ROOT,cfg,target,rounds_this_job=20,max_seconds=14400)
    after=json.loads((target/'summary.json').read_text())
    assert after['status']=='completed' and after['rounds_completed']==20
    assert after['memory'][:len(before['memory'])]==before['memory']
    save(OUT/'screen_resume.json',dict(before_rounds=before['rounds_completed'],progress=progress,
        seconds=time.monotonic()-t,prior_memory_preserved=True))
    resumed=run(ROOT,cfg,target,resume=True)
    assert resumed['memory']==after['memory'] and resumed['counters']==after['counters']
    save(OUT/'completed_resume_check.json',dict(status='passed',memory_identical=True,counters_identical=True))
    audit(cfg)

def controls(cfg):
    target=OUT/'controls';target.mkdir(exist_ok=False)
    cfg=cfg.model_copy(update={'de_workers':1,'max_physics_calls':100,'max_profile_calls':305})
    ledger=WorkLedger(target,cfg);ev=UnifiedEvaluator(ROOT,cfg,ledger)
    assert ev.contract['dataset_hash']==DATA and ev.contract['background_hash']==BG
    old=json.loads((HIST/'summary.json').read_text())
    for k in ('dataset_hash','background_hash','kernel_hash','nuclear_manifest_hash','auxiliary_and_template_hash','unitarity_policy'):
        assert ev.contract[k]==old['experiment'][k],k
    rows=[];real={}
    def evaluate(label,family,card,old_q=None,kind='historical_control'):
        item=UnifiedCandidate(id=label,family=family,amplitude_json=json.dumps(card),rationale=kind)
        t=time.monotonic();r=ev.evaluate(item,item.card());save(target/(label+'.json'),r)
        row=dict(label=label,kind=kind,family=family,status=r['status'],q=r.get('q'),reward=r.get('reward'),
            reason=r.get('reason'),old_q=old_q,delta_q=None if old_q is None or r.get('q') is None else r['q']-old_q,
            mass_GeV=card['mass_GeV'],delta_keV=card['delta_keV'],seconds=time.monotonic()-t)
        rows.append(row);save(target/'progress.json',rows);print(json.dumps(row),flush=True)
        if old_q is not None:assert r['status']=='scored' and abs(r['q']-old_q)<1e-4
        return r
    for row in old['results']:
        label=row['label'];r=json.loads((HIST/(label+'.json')).read_text())
        evaluate(label,r['family'],r['card'],row['q'])
        if label=='live_r68':continue
        card=deepcopy(r['card'])
        for b in card.get('blocks',card.get('terms',[])):
            for n in ('proton_imag','neutron_imag'):b[n]={'op':'constant','value':0.}
        evaluate(label+'_real',r['family'],card,kind='remove_only_imaginary_coefficient')
        real[label]=card
    # Exact real scalar and SP charts: reference scale unchanged, overall G
    # rescaled to the policy normalization and profiled again. No new discovery.
    scalar=deepcopy(real['s0']);scalar.update(coefficient_GeV_minus2=1e-8,max_dimension=12)
    evaluate('s0_policy_real','scalar',scalar,kind='real_historical_card_in_policy_coordinates')
    b=real['s05']['blocks'][0]
    fermion={k:deepcopy(real['s05'][k]) for k in ('name','mass_GeV','delta_keV','species','reference_GeV','halo','population')}
    fermion.update(coefficient_GeV_minus2=1e-8,max_degree=2,
        blocks=[dict(direction=1,proton=b['proton'],neutron=b['neutron'])])
    evaluate('s05_policy_real','fermion',fermion,kind='exact_generic_SP_coordinate_conversion')
    for shift in (-20.,-10.,10.,20.):
        c=deepcopy(scalar);c['delta_keV']+=shift
        evaluate('s0_real_delta_'+str(int(shift)), 'scalar',c,kind='fixed_F_fixed_mass_splitting_diagnostic_not_search')
    save(target/'summary.json',dict(rows=rows,counters=ledger.counters(),experiment=ev.contract,
        inference_tier='approximate_recast',global_pvalue=None,
        vector_policy_conversion='not performed: native I tensor is not claimed to have a finite polynomial representation in the dyad chart'))

def refine(cfg):
    s=json.loads((OUT/'screen/summary.json').read_text())
    scored=[r for r in s['memory'] if r.get('best') and r['best'].get('status')=='scored' and not r['search_audit']['all_zero']]
    if not scored:
        save(OUT/'refinement_skipped.json',dict(reason='No scored nonzero candidate in 20 attempts; no invented winner'))
        return
    winner=max(scored,key=lambda r:r['best']['reward'])
    old=json.loads((OUT/'screen/rounds'/f'{winner["round"]}_{winner["candidate_id"]}.json').read_text())
    item=UnifiedCandidate.model_validate(old['proposal']).fitted(old['best_coordinates'])
    target=OUT/'refinement';target.mkdir(exist_ok=False)
    cfg=cfg.model_copy(update={'max_rounds':1,'de_workers':8,'de_generations':19,'max_de_calls':200,'max_physics_calls':200,'max_profile_calls':605})
    save(target/'config.json',cfg.model_dump(mode='json'))
    ledger=WorkLedger(target,cfg);ev=UnifiedEvaluator(ROOT,cfg,ledger)
    t=time.monotonic();result=optimize(item,cfg,ledger,ev,1001)
    save(target/'fit.json',result)
    save(target/'summary.json',dict(source_round=winner['round'],old_best=winner['best'],best=result['best'],
        counters=ledger.counters(),outcome_counts=result['outcome_counts'],evaluations=result['evaluations'],
        seconds=time.monotonic()-t,experiment=ev.contract,scope='Same support/bounds, warm start from new screen winner; not an additional theory',
        inference_tier='approximate_recast',global_pvalue=None))
    print(json.dumps(dict(stage='refined',q=result['best']['q'] if result['best'] else None,counters=ledger.counters())),flush=True)

def audit(cfg):
    target=OUT/'screen';s=json.loads((target/'summary.json').read_text());rows=[];points=Counter();reasons=Counter()
    for p in (target/'work/de').glob('*.json'):
        result=json.loads(p.read_text());assert result['status']=='returned',p
        r=result['value'];points[r['status']]+=1
        if r['status']=='scored':
            assert abs(r['reward']-(r['q']-cfg.complexity_weight*r['complexity']['score']))<1e-8
            assert r['unitarity_summary']['status']=='passed_tested_hard_gate'
            assert r['inference_tier']=='approximate_recast' and r['global_pvalue'] is None
            f=r['fit_feedback_summary'];assert abs(f['q_bins']+f['q_aux']-r['q'])<1e-7
        else:
            assert r.get('q') is None and r.get('reward') is None
            reasons[r.get('reason','unspecified')]+=1
    total=0
    for row in s['memory']:
        a=row['search_audit'];b=row.get('best') or {};total+=row.get('evaluations',0)
        rows.append(dict(round=row['round'],**a,evaluations=row.get('evaluations',0),outcomes=row.get('outcome_counts',{}),
            q=b.get('q'),reward=b.get('reward'),mass_GeV=b.get('card',{}).get('mass_GeV'),delta_keV=b.get('card',{}).get('delta_keV'),
            construction_failure=row.get('construction_failure'),optimizer=row.get('optimization_feedback')))
    assert total==sum(points.values())==s['counters']['reserved']['de']
    assert s['counters']['unresolved']==0
    save(OUT/'evidence_audit.json',dict(status='passed',source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        dataset_hash=DATA,background_hash=BG,inference_tier='approximate_recast',global_pvalue=None,
        attempts=rows,point_outcomes=dict(points),point_reasons=dict(reasons),counters=s['counters'],
        allocation=s['search_allocation'],scope='Numerical and ledger checks, not new independent nuclear or experimental validation'))

def audit_refine(cfg):
    """Read-only reconciliation of the separately budgeted winner refinement."""
    target=OUT/'refinement';s=json.loads((target/'summary.json').read_text())
    points=Counter();reasons=Counter();scored=[]
    for p in (target/'work/de').glob('*.json'):
        record=json.loads(p.read_text());assert record['status']=='returned',p
        r=record['value'];points[r['status']]+=1
        if r['status']=='scored':
            scored.append(r)
            assert abs(r['reward']-(r['q']-cfg.complexity_weight*r['complexity']['score']))<1e-8
            assert r['unitarity_summary']['status']=='passed_tested_hard_gate'
            assert r['inference_tier']=='approximate_recast' and r['global_pvalue'] is None
            f=r['fit_feedback_summary'];assert abs(f['q_bins']+f['q_aux']-r['q'])<1e-7
        else:
            assert r.get('q') is None and r.get('reward') is None
            reasons[r.get('reason','unspecified')]+=1
    assert dict(points)==s['outcome_counts']
    assert sum(points.values())==s['evaluations']==s['counters']['reserved']['de']
    assert s['counters']['unresolved']==0 and s['counters']['real_api_calls']==0
    assert s['experiment']['dataset_hash']==DATA and s['experiment']['background_hash']==BG
    # The full evaluator contract is already persisted in both summaries.
    baseline=json.loads((OUT/'controls/summary.json').read_text())['experiment']
    for k in ('dataset_hash','background_hash','kernel_hash','nuclear_manifest_hash','auxiliary_and_template_hash','unitarity_policy'):
        assert s['experiment'][k]==baseline[k],k
    b=max(scored,key=lambda r:r['reward'])
    assert abs(b['q']-s['best']['q'])<1e-10 and abs(b['reward']-s['best']['reward'])<1e-10
    assert b['reward']>=s['old_best']['reward']-1e-8
    save(target/'evidence_audit.json',dict(status='passed',source_hash=source_fingerprint(ROOT),
        evaluator_version=EVALUATOR_VERSION,dataset_hash=DATA,background_hash=BG,
        point_outcomes=dict(points),point_reasons=dict(reasons),counters=s['counters'],
        best_q=b['q'],best_reward=b['reward'],delta_q=b['q']-s['old_best']['q'],
        inference_tier='approximate_recast',global_pvalue=None,
        scope='Per-point reward, finite hard gate, bin/auxiliary likelihood identity and ledger audit; not an independent physical validation'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('screen','resume_screen','controls','refine','audit','audit_refine'));a=p.parse_args()
    cfg=UnifiedConfig.model_validate_json(CFG.read_text());source=freeze(cfg)
    globals()[a.mode](cfg)
    assert source_fingerprint(ROOT)==source
