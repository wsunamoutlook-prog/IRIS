"""Read-only proposal audit plus two isolated historical fixed-point replays.

No proposal API, DE search, cluster mutation, or campaign memory update.
The injected historical point is a diagnostic control, never a new discovery.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[_key] = '1'
import json
import math
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.contact_search import materialize, save
from dm_discovery.contact_adapter import PairedContactEvaluator
from dm_discovery.f_grammar import FCandidate
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'benchmarks/vv_search_audit_20261024'


def main():
    snapshot = json.loads((OUT / 'cluster_snapshot.json').read_text())
    historical = json.loads((ROOT / 'benchmarks/bootstrap_cold_search_20261023_run2/search_summary.json').read_text())
    source = source_fingerprint(ROOT)
    validation = json.loads((ROOT / 'logs/validation_summary.json').read_text())
    assert validation['status'] == 'passed' and validation['source_hash'] == source
    assert snapshot['protocol']['source_hash'] == source
    for name in ('dataset_hash', 'background_hash'):
        assert historical['protocol'][name] == snapshot['protocol'][name]
    inventory = {r['id']: r for r in snapshot['inventory']}
    vv = next(k for k, v in inventory.items() if v['old_name'] == 'VV')
    rounds = [r for r in snapshot['rows'] if r['file'].startswith('rounds/')]
    coverage = []
    for row in rounds:
        selected = row.get('selected', [])
        v = [s for s in selected if s['tensor_id'] == vv]
        b = row.get('best_q') or {}
        coverage.append(dict(
            file=row['file'], arm=row['arm'], round=row['round'], branch=row['branch'],
            uniform=row['uniform'], status=row['status'],
            labels=[inventory[s['tensor_id']]['old_name'] or s['tensor_id'] for s in selected],
            degrees=[s['degree'] for s in selected], vv_selected=bool(v),
            vv_degree=v[0]['degree'] if v else None, solo_vv=bool(v) and len(selected)==1,
            parameter_count=len((row.get('proposal') or {}).get('coordinates', [])),
            evaluations=row['evaluations'], outcomes=row['outcome_counts'], q=b.get('q'),
            DE_converged=row.get('DE_converged'), file_sha256=row['file_sha256']))
    def arm_counts(arm):
        rr = [r for r in coverage if r['arm']==arm]
        ex = [r for r in rr if r['uniform']]
        return dict(
            slots=len(rr), computed=sum(r['status']=='completed_candidate' for r in rr),
            vv_in_support=sum(r['vv_selected'] for r in rr),
            solo_vv=sum(r['solo_vv'] for r in rr),
            exo_vv_any_degree=sum(r['vv_selected'] and r['branch']=='exo' for r in rr),
            exo_vv_degree1=sum(r['vv_selected'] and r['branch']=='exo' and r['vv_degree']==1 for r in rr),
            free_exo_structures=[r['labels'] for r in rr if r['branch']=='exo' and not r['uniform']],
            forced_slots=len(ex), forced_evaluations=sum(r['evaluations'] for r in ex),
            forced_scored_points=sum(r['outcomes'].get('scored', 0) for r in ex),
            forced_unsupported_points=sum(r['outcomes'].get('unsupported_physics', 0) for r in ex))
    report = dict(
        captured_utc=snapshot['captured_utc'], source_hash=source, evaluator_version=EVALUATOR_VERSION,
        dataset_hash=snapshot['protocol']['dataset_hash'], background_hash=snapshot['protocol']['background_hash'],
        snapshot_hash=digest(snapshot), historical_q=historical['best_q']['q'],
        historical_evaluator=historical['protocol']['evaluator_version'],
        q_absolute_tolerance=1e-5, api_calls=0, de_points=0,
        injected_historical_control=True, campaign_memory_modified=False,
        inference_tier='approximate_recast', global_pvalue=None,
        counts={a:arm_counts(a) for a in ('old9','expanded')}, coverage=coverage)
    card = FCandidate.model_validate(historical['best_q']['card'])
    assert len(card.blocks)==1 and card.blocks[0].contact.left=='V' and card.blocks[0].contact.right=='V'
    assert card.delta_keV<0
    assert all(getattr(card.blocks[0], n).degree==1 for n in ('proton','neutron'))
    selection = dict(tensor_id=vv, degree=1)
    for n in ('proton', 'neutron'):
        poly=getattr(card.blocks[0], n).polynomial()
        selection[n+'0']=poly.get((0,0), 0.)
        selection[n+'1']=poly.get((1,0), 0.)
    admission = {}
    for arm in ('old9','expanded'):
        context=next(r['context'] for r in rounds if r['arm']==arm and r['round']==3)
        assert context['policy']['uniform'] is False and context['policy']['branch']=='exo'
        response=dict(round=3,memory_hash=context['memory_hash'],
            rationale='Historical known-point diagnostic; never sent to provider or live memory.',
            mass_GeV=card.mass_GeV,
            splitting_coordinate=math.asinh(-card.delta_keV)/math.asinh(200000.),selected=[selection])
        item,proposal=materialize(json.dumps(response),context)
        materialized=FCandidate.model_validate_json(item.amplitude_json)
        assert abs(materialized.delta_keV-card.delta_keV)<1e-8
        assert materialized.blocks==card.blocks
        x, bounds=item.optimizer_coordinates()
        assert all(a<=v<=b for v,(a,b) in zip(x,bounds))
        admission[arm]=dict(status='accepted_by_current_materializer',coordinates=[c.model_dump(mode='json') for c in item.coordinates],
            reconstructed_delta_keV=materialized.delta_keV,formula_coefficients=selection)
    report['grammar_admission']=admission
    save(OUT/'coverage_audit.json',report)
    print(json.dumps(dict(stage='coverage',counts=report['counts'],grammar_admission={a:v['status'] for a,v in admission.items()})),flush=True)
    results={}
    forward_cache=None
    for arm in ('old9','expanded'):
        target=OUT/('fixed_point_'+arm)
        target.mkdir(exist_ok=False)
        cfg=UnifiedConfig.model_validate(snapshot['protocol']['config']).model_copy(update=dict(
            max_physics_calls=4,max_profile_calls=32,max_total_reserved_evaluations=160000,de_workers=1))
        ledger=WorkLedger(target,cfg)
        ev=PairedContactEvaluator(ROOT,cfg,ledger)
        for name in ('dataset_hash','background_hash'):
            assert ev.contract[name]==report[name]
        if forward_cache is not None:ev.forwards=forward_cache
        item=UnifiedCandidate(id=arm+'_historical_vv_control',family='fermion',
            amplitude_json=card.model_dump_json(),normalization='profiled_amplitude',
            rationale='Injected historical fixed-point audit only; no parameter search or API calls.')
        started=time.monotonic()
        result=ev.evaluate(item,card)
        save(target/'result.json',result)
        forward_cache=ev.forwards
        q=result.get('q')
        results[arm]=dict(status=result['status'],q=q,reward=result.get('reward'),
            difference_from_historical=None if q is None else q-report['historical_q'],
            reproduced=q is not None and abs(q-report['historical_q'])<=report['q_absolute_tolerance'],
            reason=result.get('reason'),unitarity=result.get('unitarity_summary'),
            counters=ledger.counters(),elapsed_seconds=time.monotonic()-started,
            result_hash=digest(result))
        print(json.dumps(dict(stage='replay',arm=arm,**{k:results[arm][k] for k in ('status','q','reward','difference_from_historical','reproduced','elapsed_seconds')})),flush=True)
    report['fixed_point_replays']=results
    report['status']='passed_diagnostic' if all(r['reproduced'] for r in results.values()) else 'replay_unresolved'
    save(OUT/'summary.json',report)


if __name__=='__main__':
    main()
