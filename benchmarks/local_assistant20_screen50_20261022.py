"""Persistent local engine; only human-visible assistant JSON proposes theory."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import json
from pathlib import Path
import time
from dm_discovery.agent_providers import ProviderConfig
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unified_agent import CampaignSession

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/local_assistant20_screen50_20261022'
OUT=BASE/'run'
INBOX=BASE/'proposals'


class Inbox:
    kind='assistant_file'
    def __init__(self):self.next_round=1
    def path(self):return INBOX/f'round_{self.next_round:02d}.json'
    def available(self):return self.path().exists()
    def propose(self,context):
        if context['round']!=self.next_round:raise ValueError('Unexpected inbox round')
        text=self.path().read_text();self.next_round+=1
        return dict(text=text,source='assistant_in_current_conversation_fresh_memory',usage=None)


def main():
    BASE.mkdir(exist_ok=True);INBOX.mkdir(exist_ok=True)
    config=UnifiedConfig(analysis_id='local-assistant20-screen50-20261022',
        provider=ProviderConfig(kind='assistant_file',max_context_bytes=300000,max_output_tokens=8192),
        max_rounds=20,de_population=25,de_generations=1,de_workers=8,de_updating='deferred',
        max_de_calls=1000,max_physics_calls=1000,max_profile_calls=3003,
        max_profile_evaluations=5000,max_total_reserved_evaluations=15015000,
        search_policy='quarter_exploration',family_reflection='every20',seed=20261022)
    (BASE/'config.json').write_text(config.model_dump_json(indent=2)+'\n')
    provider=Inbox()
    with CampaignSession(provider=provider) as session:
        resume=False
        while True:
            summary=session.run(ROOT,config,OUT,resume=resume,pause_after_round=True)
            resume=True
            print(json.dumps(dict(status=summary['status'],rounds_completed=summary['rounds_completed'],
                scored=summary['scored_candidates'],counters=summary['counters'])),flush=True)
            if summary['status']=='awaiting_assistant_proposal':
                deadline=time.monotonic()+7200
                while not provider.available():
                    if time.monotonic()>deadline:raise TimeoutError('Assistant inbox wait budget exhausted')
                    time.sleep(1)
                continue
            if summary['status']!='paused':break


if __name__=='__main__':main()
