"""Offline competing-explanation agent, with immutable round-bound proposals."""
from pathlib import Path
import argparse,json
from dm_discovery.explanation_agent import run
from dm_discovery.explanation_grammar import ExplanationConfig

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--proposal',type=Path)
    p.add_argument('--resume',action='store_true');a=p.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parents[1],ExplanationConfig.model_validate_json(a.config.read_text()),
        a.output,resume=a.resume,proposal_path=a.proposal),indent=2))
