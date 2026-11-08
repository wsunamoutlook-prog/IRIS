"""Assistant-file transport for a bounded local physical pilot; no API client."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import argparse,json,time
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import run
from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest
ROOT=Path(__file__).resolve().parents[1]
CERT=ROOT/'benchmarks/light_pole_numerics_20261027'


class AssistantFileProvider:
    offline=True
    def __init__(self,out):self.out=out
    def propose(self,context,schema):
        r=context['round'];request=self.out/'requests'/f'{r:04d}.json'
        reply=self.out/'replies'/f'{r:04d}.json'
        immutable(request,dict(context=context,schema=schema,context_hash=digest(context)))
        print(json.dumps(dict(event='awaiting_assistant',round=r,request=str(request))),flush=True)
        started=time.monotonic()
        while not reply.exists():
            if (self.out/'STOP').exists():raise RuntimeError('Local pilot stop requested')
            if time.monotonic()-started>3600:raise RuntimeError('No assistant response within one hour; no generated fallback')
            time.sleep(.25)
        raw=json.loads(reply.read_text())
        if raw.get('round')!=r or raw.get('memory_hash')!=context['memory_hash']:
            raise ValueError('Assistant response does not match the saved request')
        print(json.dumps(dict(event='assistant_response_loaded',round=r,reply_sha=digest(raw))),flush=True)
        return dict(text=json.dumps(raw),mock=False,transport_attempted=False,response_received=True,
            proposal_source='current_chat_assistant_file',external_api_calls=0)


def config(arm,points=20):
    if points==20:population=10;generations=1;batch=20 if arm=='C' else 10
    elif points==100:population=25;generations=3;batch=100 if arm=='C' else 24
    else:raise ValueError('Predeclared pilot budgets are 20 or 100 points per proposal')
    return JointConfig(arm=arm,theory_scope='three_spin_contact',pole_search=True,
        detector_response='eft2024_moments',rounds=10,point_budget=10*points,api_budget=10,
        batch_size=batch,population=population,generations=generations,workers=2,
        seed=2026102707,complete_allocation=True,search_metric='q')


def main():
    p=argparse.ArgumentParser();p.add_argument('--arm',choices=['A','B','C'],required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--points',type=int,choices=[20,100],default=20)
    p.add_argument('--resume',action='store_true');p.add_argument('--mock-score-dryrun',action='store_true')
    args=p.parse_args();cfg=config(args.arm,args.points)
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    immutable(out/'pilot_protocol.json',dict(config=cfg.model_dump(mode='json'),
        proposal_source='current_chat_assistant_file',external_api_calls=0,
        physical_scoring=not args.mock_score_dryrun,scope='ten startup proposals; not mature AI search-quality evidence'))
    s=run(ROOT,cfg,out,physical=not args.mock_score_dryrun,provider=AssistantFileProvider(out),
        inventory=CERT/'contact_inventory_final',pole_certificate=CERT/'born_matching_v2',resume=args.resume)
    print(json.dumps({k:s[k] for k in ('status','arm','rounds_completed','point_evaluations','best_q','best_reward','outcome_counts','inference_tier')},indent=2),flush=True)
    if s['status']!='completed':raise SystemExit(1)


if __name__=='__main__':main()
