"""C-primary three-spin A/B/C/D runner. Defaults to offline mock, never paid API."""
import os
for _name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'
import argparse
import json
from pathlib import Path
from .joint_policy import JointConfig
from .joint_search import run


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--arm',choices=['A','B','C','D'],default='C')
    p.add_argument('--mode',choices=['mock','physical','claude'],default='mock')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--rounds',type=int,default=100)
    p.add_argument('--point-budget',type=int,default=10000)
    p.add_argument('--api-budget',type=int,default=100)
    p.add_argument('--batch-size',type=int,default=100)
    p.add_argument('--population',type=int,default=25)
    p.add_argument('--generations',type=int,default=3)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--seed',type=int,default=2026102501)
    p.add_argument('--response',choices=['eft2024_moments','legacy_moments'],default='eft2024_moments')
    p.add_argument('--interaction-space',choices=['contact','contact_pole'],default='contact_pole')
    p.add_argument('--inventory',type=Path)
    p.add_argument('--pole-certificate',type=Path)
    p.add_argument('--credential',type=Path)
    p.add_argument('--allow-live',action='store_true')
    p.add_argument('--resume',action='store_true')
    p.add_argument('--pause-after-round',action='store_true')
    a=p.parse_args()
    # The C batch is 100 exact points; B has up to 18 agent seeds in a 25-point
    # population, then DE to the same total 100 attempts. No fake C DE stage.
    batch=a.batch_size if a.arm=='C' else min(a.batch_size,24)
    cfg=JointConfig(arm=a.arm,theory_scope='three_spin_contact',detector_response=a.response,
        pole_search=a.interaction_space=='contact_pole',
        rounds=a.rounds,point_budget=a.point_budget,api_budget=a.api_budget,batch_size=batch,
        population=a.population,generations=a.generations,workers=a.workers,seed=a.seed,
        complete_allocation=True,search_metric='q')
    provider=None
    if a.mode=='claude':
        if a.arm=='D':p.error('D forbids any provider')
        if not a.allow_live or a.credential is None:p.error('Live calls require --allow-live, --credential, and a finite approved API budget')
        from .contact_claude import ClaudeContactProvider,load_private_key
        from .joint_transport import CompactCProvider
        provider=(CompactCProvider(key=load_private_key(a.credential),allow_live=True,audit_dir=a.output/'compact_transport')
                  if a.arm in ('B','C') else ClaudeContactProvider(key=load_private_key(a.credential),allow_live=True))
    s=run(Path.cwd(),cfg,a.output,inventory=a.inventory,physical=a.mode!='mock',provider=provider,
        allow_live=a.allow_live,resume=a.resume,pause_after_round=a.pause_after_round,pole_certificate=a.pole_certificate)
    print(json.dumps({k:s[k] for k in ('status','arm','rounds_completed','point_evaluations','best_q','spin_allocation','inference_tier','api_calls_reserved')},indent=2))
    if s['status']=='blocked':raise SystemExit(1)

if __name__=='__main__':main()
