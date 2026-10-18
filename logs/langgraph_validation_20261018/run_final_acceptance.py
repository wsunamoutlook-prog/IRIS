"""Finite CLI acceptance, no live provider; preserves the preliminary runs."""
import json,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
os.chdir(ROOT)
ENV=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
LOG=ROOT/'logs/langgraph_validation_20261018'
MOCK=ROOT/'benchmarks/unified_langgraph_mock_final_20261018'
REG=ROOT/'benchmarks/unified_langgraph_regression_final_20261018'

def command(config,out,name,*flags):
    args=[sys.executable,'-m','dm_discovery','unified-agent','--config',str(config),'--output',str(out),*flags]
    with (LOG/(name+'.txt')).open('x') as f:
        r=subprocess.run(args,env=ENV,stdout=f,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError(f'{name}: inspect saved log, no automatic retry')
    s=json.loads((out/'summary.json').read_text())
    print(json.dumps(dict(step=name,status=s['status'],rounds=s['rounds_completed'],counts=s['counters']['reserved'])),flush=True)
    return s

cfg='configs/unified_agent_mock_20261018.json'
for i in range(1,4):
    s=command(cfg,MOCK,f'final_pause_{i}',*(['--resume'] if i>1 else []),'--pause-after-round')
    assert s['rounds_completed']==i and s['status']=='paused'
    (LOG/f'final_resume_round{i}.json').write_text(json.dumps(s,indent=2)+'\n')
s=command(cfg,MOCK,'final_finish','--resume')
assert s['status']=='completed' and s['rounds_completed']==5
shutil.copyfile(MOCK/'summary.json',LOG/'mock_final_completed_before_resume.json')
t=command(cfg,MOCK,'final_idempotent','--resume');assert t==s
cfg='configs/unified_agent_regression_20261018.json'
s=command(cfg,REG,'final_assistant_wait');assert s['status']=='awaiting_assistant_proposal'
ctx=json.loads((REG/'contexts/round_1.json').read_text())
p=json.loads((ROOT/'benchmarks/unified_langgraph_regression_20261018/proposal_for_regression.json').read_text())
p.update(round=ctx['round'],memory_hash=ctx['memory_hash'])
(REG/'proposal_for_regression.json').write_text(json.dumps(p,indent=2)+'\n')
s=command(cfg,REG,'final_regression','--resume','--proposal',str(REG/'proposal_for_regression.json'))
assert s['status']=='completed'
print('FINAL_ACCEPTANCE_COMPLETE',flush=True)
