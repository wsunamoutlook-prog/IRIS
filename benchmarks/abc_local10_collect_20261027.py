"""Validate and collect the completed local A/B/C physical pilot."""
from pathlib import Path
from collections import Counter
import csv,json
from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest
BASE=Path(__file__).resolve().parent/'ABC_local10_20261027'

def collect():
    arms={};experiments=[];ranking=[]
    for arm in 'ABC':
        d=BASE/arm;s=json.loads((d/'summary.json').read_text())
        assert s['status']=='completed' and s['rounds_completed']==10
        assert s['point_evaluations']==1000 and s['api_calls_reserved']==0
        assert s['contract']['physical'] and s['global_pvalue'] is None
        experiments.append(digest(s['contract']['experiment']))
        points=[r for p in sorted((d/'points').glob('*.json')) for r in json.loads(p.read_text())]
        assert len(points)==1000
        rounds=[json.loads(p.read_text()) for p in sorted((d/'rounds').glob('*.json'))]
        assert len(rounds)==10 and all(r['evaluations']==100 for r in rounds)
        ledger=[json.loads(x) for x in (d/'work.jsonl').read_text().splitlines()]
        completed={(r['kind'],r['key']) for r in ledger if r['event']=='completed'}
        reserved={(r['kind'],r['key']) for r in ledger if r['event']=='reserved'}
        assert completed==reserved,'Unknown work must not silently disappear'
        providers=[json.loads(p.read_text())['value'] for p in (d/'work/provider').glob('*.json')]
        assert len(providers)==10 and all(not p['mock'] and not p['transport_attempted'] for p in providers)
        gate_norms=[];q_errors=[]
        for p in points:
            if p['status']!='scored':
                assert p['q'] is None and p['reward'] is None
        for kind in ('de','point'):
            for path in (d/'work'/kind).glob('*.json'):
                v=json.loads(path.read_text()).get('value',{})
                if v.get('status')!='scored':continue
                gate=v['unitarity_summary'];assert gate['status']=='passed_tested_hard_gate'
                assert gate['limit']==.5 and gate['measured_norm']<=.5*(1+1e-10)
                assert v['fit']['converged']
                error=abs(v['fit_feedback_summary']['reconstruction_error']);assert error<1e-7
                gate_norms.append(gate['measured_norm']);q_errors.append(error)
        scored=sorted((p for p in points if p['status']=='scored'),key=lambda p:p['q'],reverse=True)
        assert scored and abs(scored[0]['q']-s['best_q'])<1e-10
        best=scored[0];index=int(best['id'].split('_p')[1])
        event=next(r for r in ledger if r['event']=='reserved' and r['kind'] in ('de','point')
                   and r['identity']['round']==best['round'] and r['identity']['index']==index)
        raw=json.loads((d/'work'/event['kind']/(event['key']+'.json')).read_text())['value']
        immutable(d/'best_q_full_result.json',raw)
        immutable(d/'ranking_by_q.json',scored)
        for p in scored:ranking.append(dict(arm=arm,**p))
        arms[arm]=dict(best_point=best,best_full_result_path=f'{arm}/best_q_full_result.json',
            best_q=s['best_q'],best_reward=s['best_reward'],outcomes=s['outcome_counts'],
            failure_codes=dict(Counter((p['result'].get('failure') or {}).get('code',p['status']) for p in points if p['status']!='scored')),
            rounds=s['rounds_completed'],point_evaluations=s['point_evaluations'],
            reserved_work=s['reserved_work'],timing=s['timing'],coverage=s['coverage'],
            spin_allocation=s['spin_allocation'],relationships=s['relationship_counts'],
            maximum_scored_partial_wave_norm=max(gate_norms),maximum_q_reconstruction_error=max(q_errors),
            external_api_calls=0,assistant_proposals=10)
    assert len(set(experiments))==1,'Experimental contracts differ across arms'
    ranking.sort(key=lambda p:p['q'],reverse=True)
    immutable(BASE/'ranking_by_q.json',ranking)
    result=dict(status='passed_accounting',arms=arms,source_hash=s['contract']['source_hash'],
        evaluator_version=s['contract']['evaluator_version'],experiment=s['contract']['experiment'],
        search_points=3000,assistant_proposals=30,external_api_calls=0,
        inference_tier=s['inference_tier'],global_pvalue=None,
        limitations=['Ten startup slots per arm, not mature adaptive learning.',
          'A legacy support policy differs from B/C: not an isolated optimizer comparison.',
          'First nine slots contact; tenth scalar pole only. Not full C/P/CP coverage.',
          'Current chat assistant proposals, not a paid API or validated AI-learning result.'])
    immutable(BASE/'comparison.json',result)
    with (BASE/'round_comparison.csv').open('w',newline='') as f:
        fields=['arm','round','family','branch','interaction_class','K','scored','best_q','best_reward','point_seconds']
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for arm in 'ABC':
            for p in sorted((BASE/arm/'rounds').glob('*.json')):
                r=json.loads(p.read_text());w.writerow(dict(arm=arm,round=r['round'],family=r['family'],branch=r['branch'],
                    interaction_class=r['interaction_class'],K=len(r['selected']),scored=r['outcome_counts'].get('scored',0),
                    best_q=(r.get('best_q') or {}).get('q'),best_reward=(r.get('best_reward') or {}).get('reward'),
                    point_seconds=r['point_wall_seconds']))
    print(json.dumps({a:{k:v[k] for k in ('best_q','best_reward','outcomes','failure_codes')} for a,v in arms.items()},indent=2))

if __name__=='__main__':collect()
