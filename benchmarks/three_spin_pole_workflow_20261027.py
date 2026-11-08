"""Bounded mock C/P/CP workflows; these q values have no physical meaning."""
from pathlib import Path
import argparse,json
from collections import Counter
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import run
from dm_discovery.three_spin_policy import policy,catalog
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);summary={}
    for arm in ('A','B','C','D'):
        cfg=JointConfig(arm=arm,theory_scope='three_spin_contact',pole_search=True,rounds=54,api_budget=54,
            batch_size=8,population=8,generations=0,point_budget=432,complete_allocation=True,workers=2 if arm=='C' else 1)
        out=a.output/arm
        first=run(ROOT,cfg,out,pause_after_round=True);last=run(ROOT,cfg,out,resume=True)
        before=(out/'work.jsonl').read_bytes();again=run(ROOT,cfg,out,resume=True)
        assert first['status']=='paused' and last['status']=='completed' and before==(out/'work.jsonl').read_bytes()
        rows=[json.loads(f.read_text()) for f in sorted((out/'rounds').glob('*.json'))]
        assert not any(r['validation_error'] for r in rows)
        assert last['api_calls_reserved']==0
        summary[arm]=dict(status=last['status'],rounds=last['rounds_completed'],points=last['point_evaluations'],
            interaction_classes=dict(Counter(r['interaction_class'] for r in rows)),
            spin_proposals={f:v['proposals'] for f,v in last['spin_allocation'].items()},
            pole_counts=dict(Counter(str(len(r['poles'])) for r in rows)),resume_idempotent=True,api_calls=0)
        print(arm,json.dumps(summary[arm]),flush=True)
    # Examine quota under an extreme learned spin preference without evaluating
    # any additional parameter points or using historical scores.
    history=[];later=[];cfg=cfg.model_copy(update={'arm':'C'})
    for r in range(1,217):
        pol=policy(cfg,r,catalog(),history)
        history.append(dict(family=pol['family'],branch=pol['branch'],accepted_allocation_update=
            dict(weights={'scalar':1e6,'fermion':1e-6,'vector':1e-6}) if r==72 else None))
        if r>72:later.append(pol)
    assert all(sum(p['exploration'] for p in later[i:i+4])==1 for i in range(0,len(later),4))
    summary=dict(status='passed',arms=summary,late_forced_slots=sum(p['exploration'] for p in later),late_slots=len(later),
        source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,
        global_pvalue=None,api_calls=0,learning_quality_validated=False)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':main()
