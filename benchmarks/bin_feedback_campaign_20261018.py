"""Six mixed-spin mock rounds using real frozen physics; no network transport.

Known scored amplitudes are integration anchors, not the full grammar/menu.
DE takes one generation in two coordinates per round. Later proposals change
their F offset using the same shared residual history; this is not LLM learning.
"""
import argparse
import copy
import json
from pathlib import Path
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate
from dm_discovery.unified_agent import run
from dm_discovery.fit_feedback import residual_hint
from dm_discovery.storage import write_json
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'benchmarks/unitarity_hard_campaign_20261018/comparison.json'


class MixedResidualMock:
    kind='mock'
    def __init__(self,out):self.out=out;self.old=json.loads(OLD.read_text())
    def propose(self,ctx):
        n=ctx['round'];spin=('s0','s05','s1')[(n-1)%3]
        record=self.old['spins'][spin]['best_reward'];item=copy.deepcopy(record['proposal'])
        anchor=record['best']['card'];card=copy.deepcopy(anchor);family=item['family']
        previous=[r['best'] for r in ctx['memory'] if r.get('family')==family and r.get('best')]
        if previous:card=copy.deepcopy(max(previous,key=lambda r:r['reward'])['card'])
        base='blocks' if family=='fermion_local' else 'terms'
        center=anchor[base][0]['neutron']['args'][0]['value'];hint=residual_hint(ctx)
        # First cycle includes exact historical points for regression. Next
        # cycle uses measured residuals, followed by deterministic DE profiling.
        if n>3:
            v=card[base][0]['neutron']['args'][0]['value']+hint
            card[base][0]['neutron']['args'][0]['value']=min(center+.05,max(center-.05,v))
        item.update(id=f'mixed_r{n}_{spin}',amplitude_json=json.dumps(card),
            rationale=f'Mock integration anchor, spin {spin}; shared science residual hint {hint:.8g}; one bounded DE generation, no learned policy.',
            coordinates=[dict(path='delta_keV',lower=346.8,upper=347.1,scale='linear'),
                dict(path=base+'.0.neutron.args.0.value',lower=center-.05,upper=center+.05,scale='linear')])
        item=UnifiedCandidate.model_validate(item).model_dump(mode='json')
        diag=ctx.get('fit_diagnostics');obs=dict(round=n,family=family,memory_hash=ctx['memory_hash'],
            families_in_memory=sorted({r.get('family') for r in ctx['memory'] if r.get('family')}),
            diagnostics_received=bool(diag),bins_received=sum(len(s['observed']) for s in diag['samples']) if diag else 0,
            residual_hint=hint,feedback_used_to_change_F=n>3,context_bytes=len(json.dumps(ctx,separators=(',',':')).encode()),
            diagnostic_selection=diag['selection'] if diag else None,real_api_calls=0)
        if n>1:assert obs['bins_received']==2869
        with (self.out/'mock_observations.jsonl').open('a') as f:f.write(json.dumps(obs)+'\n')
        print(json.dumps(obs),flush=True)
        return dict(text=json.dumps(dict(round=n,memory_hash=ctx['memory_hash'],strategy=item['rationale'],candidates=[item])),
            source='mixed_residual_mock',usage=None)


def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=['start','finish','check'],required=True)
    p.add_argument('--output',type=Path,default=ROOT/'benchmarks/bin_feedback_20261018/mixed_mock')
    a=p.parse_args();out=a.output.resolve()
    cfg=UnifiedConfig.model_validate_json((ROOT/'configs/unified_bin_feedback_mock_20261018.json').read_text())
    r=run(ROOT,cfg,out,resume=a.phase!='start',pause_after_round=a.phase=='start',provider=MixedResidualMock(out))
    old=json.loads(OLD.read_text())
    for k in ('dataset_hash','background_hash'):assert r['contract']['experiment'][k]==old[k]
    assert r['counters']['real_api_calls']==0
    if a.phase=='start':assert r['status']=='paused' and r['rounds_completed']==1
    else:
        assert r['status']=='completed' and r['rounds_completed']==6 and r['scored_candidates']==6
        assert {x['family'] for x in r['memory']}=={'scalar','fermion_local','vector'}
        snap=dict(counters=r['counters'],memory_hash=digest(r['memory']))
        if a.phase=='finish':write_json(out/'before_completed_resume.json',snap)
        else:
            assert snap==json.loads((out/'before_completed_resume.json').read_text())
            assert len((out/'mock_observations.jsonl').read_text().splitlines())==6
            write_json(out/'resume_verified.json',dict(status='passed',separate_process_pause_resume=True,completed_resume_no_replay=True,**snap))
    print(json.dumps(dict(phase=a.phase,status=r['status'],rounds=r['rounds_completed'],counters=r['counters']),indent=2),flush=True)


if __name__=='__main__':main()
