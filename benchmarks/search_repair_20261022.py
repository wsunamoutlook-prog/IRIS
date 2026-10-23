"""Bounded offline integration and four frozen-input replays; no paid provider."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import json
from pathlib import Path
import time
from collections import Counter

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.agent_providers import ProviderConfig
from dm_discovery.unified_provider import UnifiedMockProvider
from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_campaign import drive

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'benchmarks/search_repair_verified_20261022_v2'
AUDIT=ROOT/'benchmarks/search_design_audit_20261022'


class FixedMock(UnifiedMockProvider):
    def propose(self,context):
        result=super().propose(context);p=json.loads(result['text'])
        p['candidates'][0]['coordinates']=[]
        result['text']=json.dumps(p)
        return result


def save(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


def main():
    OUT.mkdir(exist_ok=False)
    live=json.loads((AUDIT/'raw/summary.json').read_text())
    baseline=json.loads((AUDIT/'fixed_replay/summary.json').read_text())
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    source=source_fingerprint(ROOT)
    assert validation['status']=='passed' and validation['source_hash']==source
    cfg=UnifiedConfig.model_validate(live['contract']['config']).model_copy(update={
        'analysis_id':'search-repair-fixed-controls', 'provider':ProviderConfig(kind='mock',max_context_bytes=300000),
        'de_workers':2,'de_generations':0,'de_population':5,'max_rounds':36,
        'max_de_calls':180,'max_physics_calls':200,'family_reflection':'off'})
    protocol=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,
        dataset_hash=baseline['experiment']['dataset_hash'],background_hash=baseline['experiment']['background_hash'],
        q_absolute_tolerance=1e-4,unitarity_policy=cfg.unitarity.model_dump(mode='json'),
        fixed_controls=4,mock_fixed_rounds_per_run=36,mock_DE_rounds=12,mock_DE_population=5,mock_DE_generations=1,
        scope='Four historically seeded q regressions; real-data evaluator plumbing under mock proposals. No autonomous discovery, no paid API, no toys.',
        inference_tier='approximate_recast',global_pvalue=None)
    save('protocol.json',protocol)
    fixed=OUT/'fixed';fixed.mkdir()
    ledger=WorkLedger(fixed,cfg);evaluator=UnifiedEvaluator(ROOT,cfg,ledger)
    for key in ('dataset_hash','background_hash','kernel_hash','nuclear_manifest_hash','auxiliary_and_template_hash','unitarity_policy'):
        assert evaluator.contract[key]==baseline['experiment'][key],key
    replays=[]
    for old in baseline['results']:
        label=old['label'];row=json.loads((AUDIT/f'fixed_replay/{label}.json').read_text())
        item=UnifiedCandidate(id='replay_'+label,family=row['family'],amplitude_json=json.dumps(row['card']),
            rationale='Frozen historical control, no structure or parameter search')
        start=time.monotonic();new=evaluator.evaluate(item,item.card())
        (fixed/(label+'.json')).write_text(json.dumps(new,indent=2)+'\n')
        entry=dict(label=label,status=new['status'],old_q=old['q'],q=new.get('q'),
            delta_q=None if new.get('q') is None else new['q']-old['q'],
            reward=new.get('reward'),complexity=new.get('complexity'),seconds=time.monotonic()-start)
        assert entry['delta_q'] is not None and abs(entry['delta_q'])<=1e-4
        replays.append(entry);print(json.dumps(entry),flush=True)
    save('fixed_replays.json',dict(protocol=protocol,results=replays,counters=ledger.counters()))

    # Same 36-slot policy uninterrupted and across an actual process-session
    # boundary. Each slot is a fixed point, deliberately not a DE search.
    timings={};summaries={}
    for name,chunks in [('mock_direct',(36,)),('mock_resumed',(18,18))]:
        config=cfg.model_copy(update={'analysis_id':'search-repair-36-fixed-mock'})
        start=time.monotonic()
        for chunk in chunks:
            progress=drive(ROOT,config,OUT/name,rounds_this_job=chunk,
                run_options=dict(provider=FixedMock()))
            print(json.dumps(dict(run=name,progress=progress)),flush=True)
        summary=json.loads((OUT/name/'summary.json').read_text())
        assert summary['status']=='completed' and summary['rounds_completed']==36
        assert summary['counters']['real_api_calls']==0
        assert summary['proposal_validation_failures']==0
        assert summary['search_allocation']['admitted_exploration_fraction']>=.25
        assert not summary['search_allocation']['physics_coverage']['missing_scored_sectors']
        summaries[name]=summary;timings[name]=time.monotonic()-start
    assert summaries['mock_direct']['memory']==summaries['mock_resumed']['memory']
    assert summaries['mock_direct']['counters']==summaries['mock_resumed']['counters']
    save('mock_resume_comparison.json',dict(status='passed',rounds=36,timings=timings,
        memory_identical=True,counters_identical=True,
        coverage=summaries['mock_direct']['search_allocation']['physics_coverage'],
        scope='Scripted fixed-point protocol coverage; not autonomous exploration quality'))

    # Exercise actual DE and real physics, including all three spin sectors,
    # with a small explicit budget. This is not the production 500-point budget.
    config=cfg.model_copy(update={'analysis_id':'search-repair-DE-smoke','max_rounds':12,'de_generations':1})
    start=time.monotonic()
    progress=drive(ROOT,config,OUT/'mock_de',rounds_this_job=12)
    s=json.loads((OUT/'mock_de/summary.json').read_text())
    assert s['status']=='completed' and s['rounds_completed']==12
    assert s['proposal_validation_failures']==0 and s['counters']['real_api_calls']==0
    assert {r['best']['spin'] for r in s['memory'] if r.get('best')}=={0.,.5,1.}
    final=dict(protocol=protocol,status='passed',replays=replays,
        mock_fixed_resume='identical',mock_de=dict(rounds=12,seconds=time.monotonic()-start,
            counters=s['counters'],allocation=s['search_allocation'],
            outcomes=dict(sum((Counter(r.get('outcome_counts',{})) for r in s['memory']),Counter()))))
    save('summary.json',final)
    print(json.dumps(dict(status='passed',output=str(OUT))),flush=True)


if __name__=='__main__':main()
