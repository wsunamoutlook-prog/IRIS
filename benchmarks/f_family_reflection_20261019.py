"""Scripted optional F-family lifecycle + DE replay; NOT an LZ search."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
# Reuse the audited test fixtures explicitly. Their objective is mathematical,
# their scripted decisions are not AI reasoning; registration uses real gates.
sys.path.insert(0,str(ROOT/'tests'))
from test_f_family_reflection import FixtureEvaluator,ReflectionFixtureProvider,config
from dm_discovery.unified_agent import run
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True)
    out=Path(p.parse_args().output).resolve()
    if out.exists():raise ValueError('Preserve evidence; choose a new output directory')
    cfg=config(max_rounds=65,de_workers=8,de_updating='deferred',de_population=8,de_generations=1,
        max_de_calls=1040,max_physics_calls=1040)
    kwargs=dict(evaluator_factory=FixtureEvaluator,provider=ReflectionFixtureProvider())
    paused=run(ROOT,cfg,out/'parallel',pause_after_round=True,**kwargs)
    a=run(ROOT,cfg,out/'parallel',resume=True,**kwargs)
    again=run(ROOT,cfg,out/'parallel',resume=True,**kwargs)
    b=run(ROOT,cfg.model_copy(update={'de_workers':1}),out/'serial',**kwargs)
    checks=dict(completed=a['status']==b['status']=='completed',paused=paused['status']=='paused',
        memory_exact=a['memory']==b['memory'],counters_exact=a['counters']==b['counters'],
        replay_free=again['counters']==a['counters'],all_candidates_admitted=a['proposal_validation_failures']==0,
        optional_paths=a['family_extensions']['decisions']==dict(registered=1,pending_support=1,declined=1),
        actually_used=a['family_extensions']['evaluated_families']==1,
        quota=a['search_allocation']['admitted_exploration_fraction']>=.25,
        no_additional_calls=a['counters']['mock_calls']==65 and a['counters']['real_api_calls']==0,
        one_registration_check=a['counters']['reserved']['family_validation']==1)
    result=dict(status='passed' if all(checks.values()) else 'failed',checks=checks,
        source_hash=source_fingerprint(ROOT),inference_tier='synthetic_test',dataset_hash=a['contract']['experiment']['dataset_hash'],
        evaluator_version=a['contract']['evaluator_version'],families=sorted({r['family'] for r in a['memory'] if 'family' in r}),
        allocation=a['search_allocation'],extensions=a['family_extensions'],counters=a['counters'],
        real_api_calls=0,experimental_fits=0,cluster_submitted=False,global_pvalue=None,
        evidence='65 scripted proposal rounds per execution; 8 initial DE points and 1 evolution generation per candidate; mathematical objective; real native seed gates for family registration')
    write_json(out/'certificate.json',result);print(json.dumps(result,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
