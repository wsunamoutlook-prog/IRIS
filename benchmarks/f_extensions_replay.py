"""Fixed numerical-repair replay of the earlier actual assistant feedback run."""
from pathlib import Path
import json,argparse
from dm_discovery.f_agent import FSearchConfig,FProposal,run
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
out=args.output.resolve();cfg=FSearchConfig.model_validate_json((ROOT/'configs/f_extensions_agent_20261013.json').read_text())
r=run(ROOT,cfg,out)
for number in range(1,4):
    context=json.loads((out/f'round_{number:02d}/context.json').read_text())
    old=json.loads((ROOT/f'benchmarks/f_extensions_agent_20261013/assistant_proposal_{number:02d}.json').read_text())
    old['memory_hash']=context['memory_hash']
    old['strategy']='Numerical repair replay of the preserved actual assistant feedback choices; this rerun is not a new independent adaptive search. '+old['strategy']
    proposal=FProposal.model_validate(old);path=out/f'assistant_proposal_{number:02d}.json'
    path.write_text(proposal.model_dump_json(indent=2)+'\n')
    r=run(ROOT,cfg,out,resume=True,proposal_path=path)
    print(json.dumps(dict(completed_round=number,scored=r['scored_candidates'],counters=r['counters'])),flush=True)
assert r['status']=='completed' and r['scored_candidates']==10
print(json.dumps({k:v for k,v in r.items() if k!='best'},indent=2))
