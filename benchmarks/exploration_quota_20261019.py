"""Offline allocation/parallel replay. All scores here are mathematical fixtures."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse
import json
import math
from pathlib import Path

from dm_discovery.storage import write_json
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unified_agent import run
from dm_discovery.search import source_fingerprint


class MathematicalEvaluator:
    def __init__(self,root,config,ledger):
        self.root=Path(root);self.ledger=ledger;self.null=None
        self.contract=dict(inference_tier='synthetic_test',dataset_hash='exploration-allocation-mathematical-fixture-v1')
    def evaluate(self,item,card):
        def calculate():
            # Deliberately not the real detector, physics, or likelihood.
            q=10-(math.log10(card.mass_GeV)-2.713678)**2
            return dict(status='scored',reward=q,q=q,family=item.family,card=card.model_dump(mode='json'))
        return self.ledger.perform('physics',dict(card=card.identity),calculate)['value']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output).resolve()
    if out.exists():raise ValueError('Preserve existing evidence; choose a new output path')
    root=Path(__file__).resolve().parents[1]
    config=UnifiedConfig(analysis_id='exploration20-offline',max_rounds=20,search_policy='quarter_exploration',
        de_workers=8,de_updating='deferred',de_population=8,de_generations=0,max_de_calls=160,max_physics_calls=160)
    kwargs=dict(evaluator_factory=MathematicalEvaluator)
    initial=run(root,config,out/'parallel',pause_after_round=True,**kwargs)
    parallel=run(root,config,out/'parallel',resume=True,**kwargs)
    replay=run(root,config,out/'parallel',resume=True,**kwargs)
    serial=run(root,config.model_copy(update={'de_workers':1}),out/'serial',**kwargs)
    checks=dict(paused=initial['status']=='paused',complete=parallel['status']==serial['status']=='completed',
        all_proposals_admitted=parallel['proposal_validation_failures']==0,
        exact_memory=parallel['memory']==serial['memory'],exact_counters=parallel['counters']==serial['counters'],
        resume_no_extra_work=replay['counters']==parallel['counters'],
        exploration_quota=parallel['search_allocation']['admitted_exploration']==5,
        de_counts=parallel['search_allocation']['exploration_de_evaluations']==40 and parallel['search_allocation']['exploitation_de_evaluations']==120)
    certificate=dict(status='passed' if all(checks.values()) else 'failed',source_hash=source_fingerprint(root),
        inference_tier='synthetic_test',checks=checks,allocation=parallel['search_allocation'],
        families=sorted({r['family'] for r in parallel['memory']}),
        real_api_calls=0,experimental_fits=0,cluster_submitted=False,global_pvalue=None)
    write_json(out/'certificate.json',certificate)
    print(json.dumps(certificate,indent=2))
    return 0 if all(checks.values()) else 1


if __name__=='__main__':raise SystemExit(main())
