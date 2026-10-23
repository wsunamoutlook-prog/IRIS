"""Predeclared parameter-only refinement of the top three local screening groups."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import json
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate,UnifiedProposal
from dm_discovery.agent_providers import ProviderConfig
from dm_discovery.unified_agent import CampaignSession
ROOT=Path(__file__).resolve().parents[1]
SCREEN=ROOT/'benchmarks/local_assistant20_screen50_20261022'
BASE=ROOT/'benchmarks/local_assistant20_refine3_20261022'
class RefineProvider:
    kind='assistant_file'
    def __init__(self,selected):self.selected=selected
    def available(self):return True
    def propose(self,context):
        row=self.selected[context['round']-1]
        d=json.loads((SCREEN/f'proposals/round_{row["round"]:02d}.json').read_text())['candidates'][0]
        d.update(id=f'refine_from_r{row["round"]:02d}',amplitude_json=json.dumps(row['best']['card']),
                 rationale='Parameter-only 500-point refinement selected by the predeclared ranking of this fresh-memory 20-group screen. Same coordinate bounds, fitted screening seed, no historical campaign input.')
        p=UnifiedProposal(round=context['round'],memory_hash=context['memory_hash'],strategy='Refine the frozen top-three screening groups in reward order; these are not new independent structures.',candidates=(UnifiedCandidate.model_validate(d),))
        (BASE/f'proposal_{context["round"]}.json').write_text(p.model_dump_json(indent=2)+'\n')
        return dict(text=p.model_dump_json(),source='assistant_authored_top_three_parameter_refinement',usage=None)
def main():
    summary=json.loads((SCREEN/'run/summary.json').read_text());assert summary['status']=='completed' and summary['rounds_completed']==20
    memory=json.loads((SCREEN/'run/memory/round_20.json').read_text())['memory']
    selected=sorted([r for r in memory if r.get('best') and r['best']['status']=='scored'],key=lambda r:(-r['best']['reward'],-r['best']['q'],r['round']))[:3]
    assert len(selected)==3
    BASE.mkdir(exist_ok=True)
    (BASE/'selection.json').write_text(json.dumps(dict(criterion='reward descending, q descending, round ascending; no deduplication',selected=selected),indent=2)+'\n')
    config=UnifiedConfig(analysis_id='local-assistant20-top3-refinement-20261022',provider=ProviderConfig(kind='assistant_file',max_context_bytes=300000,max_output_tokens=8192),max_rounds=3,de_population=25,de_generations=19,de_workers=8,de_updating='deferred',max_de_calls=1500,max_physics_calls=1500,max_profile_calls=4503,max_profile_evaluations=5000,max_total_reserved_evaluations=22515000,search_policy='off',family_reflection='off',seed=20261023)
    (BASE/'config.json').write_text(config.model_dump_json(indent=2)+'\n')
    with CampaignSession(provider=RefineProvider(selected)) as session:
        resume=False
        while True:
            result=session.run(ROOT,config,BASE/'run',resume=resume,pause_after_round=True);resume=True
            print(json.dumps(dict(status=result['status'],rounds_completed=result['rounds_completed'],scored=result['scored_candidates'],counters=result['counters'])),flush=True)
            if result['status']!='paused':break
if __name__=='__main__':main()
