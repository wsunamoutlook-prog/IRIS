"""Run or resume bounded full-F rounds; no paid API provider is enabled."""
from pathlib import Path
import argparse,json
from dm_discovery.f_agent import FSearchConfig,run
p=argparse.ArgumentParser();p.add_argument('--config',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
p.add_argument('--proposal',type=Path);p.add_argument('--resume',action='store_true');a=p.parse_args()
r=run(Path(__file__).resolve().parents[1],FSearchConfig.model_validate_json(a.config.read_text()),a.output,resume=a.resume,proposal_path=a.proposal)
print(json.dumps({k:v for k,v in r.items() if k!='best'},indent=2))
