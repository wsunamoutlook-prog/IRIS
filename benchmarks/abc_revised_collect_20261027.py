"""Collect the C-budget-revised pilot; do not conflate batches and structures."""
from pathlib import Path
from collections import Counter
import argparse,csv,json
from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest
BASE=Path(__file__).resolve().parent/'ABC_local10_20261027'

def read(path):return json.loads(path.read_text())

def collect(selected_arms='ABC'):
    arms={};all_ranked=[];experiments=[];round_table=[]
    for arm in selected_arms:
        destinations=[(BASE/arm,1,10)] if arm!='C' else [(BASE/'C',1,6),(BASE/'C1000/C',7,46)]
        destination=destinations[-1][0];points=[];rounds=[];records=[];gate_norms=[];errors=[]
        expected=1000 if arm!='C' else 4600
        for directory,first,last in destinations:
            contract=read(directory/'contract.json');experiments.append(digest(contract['experiment']))
            assert contract['physical']
            ledger=[json.loads(line) for line in (directory/'work.jsonl').read_text().splitlines()]
            completed={(e['kind'],e['key']) for e in ledger if e['event']=='completed'}
            reserved={(e['kind'],e['key']) for e in ledger if e['event']=='reserved'}
            assert completed==reserved,'Unknown work outcomes remain'
            proposals=[e for e in ledger if e['event']=='reserved' and e['kind']=='provider' and first<=e['identity']['round']<=last]
            assert len(proposals)==last-first+1
            for event in proposals:
                reply=read(directory/'work/provider'/(event['key']+'.json'))
                assert reply['status']=='returned'
                value=reply['value'];assert value['external_api_calls']==0 and not value['transport_attempted'] and not value['mock']
            for r in range(first,last+1):
                row=read(directory/'rounds'/f'{r:04d}.json');pts=read(directory/'points'/f'{r:04d}.json')
                assert row['evaluations']==100 and len(pts)==100 and row['points_ref']['hash']==digest(pts)
                assert not row.get('provider_failure') and not row.get('validation_error')
                request=read(directory/'requests'/f'{r:04d}.json')['context']
                response=read(directory/'replies'/f'{r:04d}.json')
                assert response['memory_hash']==request['memory_hash']
                macro=row.get('macro_round',r);within=row.get('batch_within_macro',1)
                rounds.append(row)
                for point in pts:
                    item=dict(point,arm=arm,macro_round=macro,batch_within_macro=within,source_directory=str(directory))
                    points.append(item)
                for event in ledger:
                    if event['event']!='reserved' or event['kind'] not in ('de','point') or event['identity'].get('round')!=r:continue
                    value=read(directory/'work'/event['kind']/(event['key']+'.json')).get('value',{})
                    records.append((directory,event,value))
                    if value.get('status')!='scored':
                        assert value.get('q') is None and value.get('reward') is None;continue
                    gate=value['unitarity_summary'];assert gate['status']=='passed_tested_hard_gate' and gate['limit']==.5
                    assert gate['measured_norm']<=.5*(1+1e-10) and value['fit']['converged']
                    err=abs(value['fit_feedback_summary']['reconstruction_error']);assert err<1e-7
                    gate_norms.append(gate['measured_norm']);errors.append(err)
                round_table.append(dict(arm=arm,macro=macro,batch=within,family=row['family'],branch=row['branch'],
                    K=len(row['selected']),interaction_class=row['interaction_class'],points=100,
                    scored=row['outcome_counts'].get('scored',0),best_q=(row.get('best_q') or {}).get('q')))
        assert len(points)==len(records)==expected
        assert len({p['id'] for p in points})==expected
        if arm=='C':
            assert sum(p['origin']=='broad' for p in points if p['round']>=7)==1000
            for macro in range(7,11):
                selected=[p for p in points if p['macro_round']==macro]
                assert len(selected)==1000 and len({p['structure_id'] for p in selected})==1
        ranked=sorted((p for p in points if p['status']=='scored'),key=lambda p:p['q'],reverse=True)
        assert ranked
        best=ranked[0];index=int(best['id'].split('_p')[1])
        source,event,full=next(x for x in records if str(x[0])==best['source_directory'] and x[1]['identity']['round']==best['round'] and x[1]['identity']['index']==index)
        immutable(destination/'ranking_by_q.json',ranked);immutable(destination/'best_q_full_result.json',full)
        prefixes=[p for p in points if p['batch_within_macro']==1]
        arms[arm]=dict(point_attempts=expected,macro_allocations=10,feedback_batches=len(rounds),best_q=best['q'],
            best_reward=max(p['reward'] for p in ranked),best_point=best,
            outcome_counts=dict(Counter(p['status'] for p in points)),
            first_100_per_structure_best_q=max((p['q'] for p in prefixes if p['status']=='scored'),default=None),
            prefix_caveat='Diagnostic prefixes only; later macro proposals can use the enlarged earlier C feedback. Not a fresh equal-budget ablation.',
            maximum_scored_unitarity_norm=max(gate_norms),maximum_q_reconstruction_error=max(errors),
            failures=dict(Counter((p['result'].get('failure') or {}).get('code',p['status']) for p in points if p['status']!='scored')),
            external_api_calls=0,output_directory=str(destination))
        all_ranked.extend(ranked)
    assert len(set(experiments))==1
    result=dict(status='passed_accounting',arms=arms,search_point_attempts=sum(v['point_attempts'] for v in arms.values()),equal_arm_budget=False,
        collected_arms=list(selected_arms),full_study_complete=selected_arms=='ABC',
        external_api_calls=0,source_hash=contract['source_hash'],evaluator_version=contract['evaluator_version'],
        experiment=contract['experiment'],inference_tier=contract['experiment']['inference_tier'],global_pvalue=None,
        limitations=['A/B use 1000 points each; C uses 4600 after the user changed its budget during round 6.',
            'Current-chat assistant file proposals, not a paid API campaign or demonstrated autonomous learning.',
            'A startup support policy differs from B/C. Ten macro allocations are not mature coverage.',
            'First nine macro slots contact; tenth scalar pole. Not all-spin pole/loop coverage.',
            'Original C offline provider cancellation at slot 7 is an intentional budget transition, not a physics failure.'])
    prefix='revised' if selected_arms=='ABC' else 'partial_'+selected_arms
    immutable(BASE/(prefix+'_comparison.json'),result)
    immutable(BASE/(prefix+'_ranking_by_q.json'),sorted(all_ranked,key=lambda p:p['q'],reverse=True))
    with (BASE/(prefix+'_round_comparison.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(round_table[0]));writer.writeheader();writer.writerows(round_table)
    print(json.dumps({a:{k:v[k] for k in ('point_attempts','best_q','best_reward','outcome_counts')} for a,v in arms.items()},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--arm',choices=list('ABC'));args=p.parse_args()
    collect(args.arm or 'ABC')
