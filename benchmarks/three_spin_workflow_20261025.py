"""Offline A/B/C/D startup, learned allocation, eight-worker and resume check.

Synthetic objective and scripted provider: this proves orchestration, NOT that
an LLM learned physics or that these q values describe LZ.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from collections import Counter
import json,argparse
from dm_discovery.joint_search import run,MockProvider
from dm_discovery.joint_policy import JointConfig
from dm_discovery.three_spin_policy import FAMILIES
from dm_discovery.joint_transport import encode_proposal,decode_wire
from dm_discovery.schemas import digest
ROOT=Path(__file__).resolve().parents[1]

class AdaptiveMock(MockProvider):
    def propose(self,context,schema):
        reply=super().propose(context,schema)
        if context['policy']['forced_support']==[]:return reply
        raw=json.loads(reply['text'])
        if context['round']==73 and context['arm'] in ('B','C'):
            examples=[]
            for family in FAMILIES:
                p=next((p for p in context['parameter_memory'] if p['family']==family and p['status']=='scored'),None)
                if p is not None:examples.append(p)
            assert len(examples)==3
            # Deliberately strong, scripted preference to exercise the explorer floor.
            raw['allocation_update']=dict(weights=[dict(key=f,value=100 if f=='vector' else 1) for f in FAMILIES],
                rationale='OFFLINE transport/allocation stress test, not inferred spin preference',
                evidence=['history:'+p['id'] for p in examples])
        if context['arm'] in ('B','C'):raw=decode_wire(encode_proposal(raw),context)
        reply['text']=json.dumps(raw);return reply

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);summaries={}
    inventory=json.loads((ROOT/'benchmarks/ABCD_three_spin_20261025/inventory_final/matching_inventory.json').read_text())
    for arm in 'ABCD':
        out=a.output/arm
        c=JointConfig(arm=arm,theory_scope='three_spin_contact',detector_response='eft2024_moments',
            rounds=96,api_budget=96,point_budget=768,batch_size=8,population=8,generations=0,
            complete_allocation=True,workers=8,seed=2026102501)
        kw=dict(inventory=inventory)
        if arm!='D':kw['provider']=AdaptiveMock()
        first=run(ROOT,c,out,pause_after_round=True,**kw);assert first['status']=='paused'
        result=run(ROOT,c,out,resume=True,**kw)
        assert result['status']=='completed' and result['rounds_completed']==96,result
        journal=(out/'work.jsonl').read_bytes();again=run(ROOT,c,out,resume=True,**kw)
        assert journal==(out/'work.jsonl').read_bytes()
        rows=[json.loads(x.read_text()) for x in sorted((out/'rounds').glob('*.json'))]
        assert Counter(x['family'] for x in rows[:72])=={f:24 for f in FAMILIES}
        assert not any(x['validation_error'] for x in rows if x['policy']['forced_support']!=[])
        assert result['allocation_updates']==(1 if arm in 'BC' else 0)
        assert result['api_calls_reserved']==0
        if arm in 'BC':
            assert sum(x['policy']['exploration'] for x in rows[72:])==6
            assert Counter(x['family'] for x in rows[72:] if x['policy']['exploration'])=={f:2 for f in FAMILIES}
        if arm=='D':assert result['mock_calls']==0 and result['memory_enabled'] is False
        summaries[arm]={k:result[k] for k in ('status','rounds_completed','point_evaluations','spin_allocation',
            'allocation_updates','mock_calls','api_calls_reserved','outcome_counts','coverage')}
        print(json.dumps(dict(arm=arm,**summaries[arm])),flush=True)
    result=dict(status='passed',inference_tier='synthetic_test',global_pvalue=None,physical_search=False,
        exact_resume=True,workers=8,arms=summaries,note='q intentionally omitted: this is a scripted synthetic protocol test')
    (a.output/'summary.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
