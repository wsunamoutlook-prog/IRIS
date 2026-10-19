"""Offline Responses protocol + real frozen evaluator. Never sends HTTP.

Run start, finish and check in separate processes. These fixed fixture proposals
test integration/feedback, not LLM reasoning or new discovery performance.
"""
import argparse
import json
import os
from pathlib import Path
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate
from dm_discovery.unified_provider import UnifiedResponsesProvider
from dm_discovery.unified_agent import run
from dm_discovery.storage import write_json
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/agent_readiness_20261018'
OLD=ROOT/'benchmarks/unitarity_hard_campaign_20261018'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--phase',required=True,choices=('start','finish','check'))
    parser.add_argument('--output',type=Path,default=BASE/'real_chain')
    args=parser.parse_args();out=args.output.resolve()
    cfg=UnifiedConfig.model_validate_json((ROOT/'configs/agent_readiness_offline_20261018.json').read_text())
    old=json.loads((OLD/'comparison.json').read_text())
    # Deliberately unrelated to any real credential; the injected transport has
    # no network function. This value is not serialized into the artifacts.
    os.environ[cfg.provider.key_env]='offline-fixture-not-a-credential'
    calls_path=out/'offline_transport_observations.jsonl'
    def observations():
        return [json.loads(s) for s in calls_path.read_text().splitlines()] if calls_path.exists() else []
    def transport(payload,key,timeout):
        assert key=='offline-fixture-not-a-credential'
        assert payload['store'] is False and 'tools' not in payload
        assert payload['text']['format']['strict'] is True
        ctx=json.loads(payload['input']);n=ctx['round']
        assert n==len(observations())+1
        assert len(payload['input'].encode())<=cfg.provider.max_context_bytes
        if n==1:
            candidates=[dict(id='invalid_card',family='scalar',amplitude_json='{"invented":true}',
                rationale='Deliberate protocol fixture: inner validation must report a repairable error.',coordinates=[],normalization='profiled_amplitude')]
        else:
            if n==2:assert ctx['memory'][0]['validation_error']
            if n>=3:
                assert any(r.get('best') for r in ctx['memory'])
                assert any(f['status']=='physical_rejection' for r in ctx['memory'] for f in r.get('failures',[]))
            spin=('s0','s05','s1')[n-2];record=old['spins'][spin]['best_reward']
            card=record['best']['card'];item=dict(record['proposal'])
            item.update(id='offline_'+spin,amplitude_json=json.dumps(card),
                rationale='Offline fixture: carry the validated historical amplitude through the live protocol and bounded DE.',
                coordinates=[dict(path='delta_keV',lower=346.8,upper=347.1,scale='linear')])
            candidates=[UnifiedCandidate.model_validate(item).model_dump(mode='json')]
            if n==2:
                control=json.loads((OLD/'proposals/s0/round_1.json').read_text())['candidates'][0]
                candidates.insert(0,control)
        text=json.dumps(dict(round=n,memory_hash=ctx['memory_hash'],
            strategy='Scripted integration fixture, not an LLM proposal or adaptive discovery claim.',candidates=candidates))
        with calls_path.open('a') as f:
            f.write(json.dumps(dict(round=n,context_bytes=len(payload['input'].encode()),
                memory_hash=ctx['memory_hash'],memory_entries=len(ctx['memory']),
                received_validation_feedback=any(r.get('validation_error') for r in ctx['memory']),
                received_physical_feedback=any(f['status']=='physical_rejection' for r in ctx['memory'] for f in r.get('failures',[])),
                real_api_calls=0))+'\n')
        return dict(id=f'resp_offline_{n}',status='completed',
            output=[dict(type='reasoning',summary=[]),dict(type='message',role='assistant',
                content=[dict(type='output_text',text=text,annotations=[])])],
            usage=dict(input_tokens=10,output_tokens=20,total_tokens=30))
    provider=UnifiedResponsesProvider(cfg.provider,transport=transport)
    before=observations()
    result=run(ROOT,cfg,out,provider=provider,resume=args.phase!='start',pause_after_round=args.phase=='start')
    assert result['counters']['real_api_calls']==0
    for k in ('dataset_hash','background_hash'):
        assert result['contract']['experiment'][k]==old[k]
    if args.phase=='start':
        assert result['status']=='paused' and len(observations())==1
        assert result['proposal_validation_failures']==1 and not result['has_scored_result']
    else:
        assert result['status']=='completed' and result['rounds_completed']==4
        assert result['scored_candidates']==3 and len(observations())==4
        assert {r['family'] for r in result['memory'] if r.get('best')}=={'scalar','fermion_local','vector'}
        assert result['counters']['reserved']['de']==16
        failures=[f for r in result['memory'] for f in r.get('failures',[])]
        assert any(f['status']=='physical_rejection' for f in failures)
        assert all(f['reward'] is None for f in failures)
        if args.phase=='finish':
            write_json(out/'before_completed_resume.json',dict(counters=result['counters'],memory_hash=digest(result['memory'])))
        else:
            saved=json.loads((out/'before_completed_resume.json').read_text())
            assert result['counters']==saved['counters'] and digest(result['memory'])==saved['memory_hash']
            assert observations()==before
            report=dict(status='passed',provider_evidence='injected_offline_responses_transport',
                live_provider_access_validated=False,live_quality_validated=False,real_api_calls=0,
                separate_process_pause_resume=True,completed_resume_no_replay=True,
                data_and_background_unchanged=True,contract=result['contract'],counters=result['counters'],
                synthetic_transport_usage=True,observations=observations(),
                inference_tier='approximate_recast',global_pvalue=None,
                candidates=[dict(candidate=r.get('candidate_id'),family=r.get('family'),
                    outcomes=r.get('outcome_counts'),best=r.get('best')) for r in result['memory']],
                note='Four scripted Responses envelopes, three scored spin candidates, one hard-gate rejection; no new search-quality or experimental validation claim.')
            write_json(out/'verification.json',report)
    print(json.dumps(dict(phase=args.phase,status=result['status'],rounds=result['rounds_completed'],
        scored_candidates=result['scored_candidates'],counters=result['counters']),indent=2),flush=True)


if __name__=='__main__':main()
