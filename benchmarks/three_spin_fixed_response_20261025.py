"""Fixed amplitudes before/after public EFT2024 response; no theory search.

The primary O1 point is m=1 TeV, delta=300 keV, equal p/n coefficients.
This checks the full conditional forward/profile chain, not reproduction of the
collaboration's unavailable likelihood or discovery significance.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import json,argparse,math
import numpy as np
from scipy.optimize import brentq
from dm_discovery.joint_search import JointLedger,runtime_config,build_graph,MockProvider
from dm_discovery.joint_policy import JointConfig,ParameterPoint,structure_id
from dm_discovery.joint_memory import parameters,point_record
from dm_discovery.three_spin_policy import catalog,materialize_point
from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
from dm_discovery.unified_schema import UnifiedCandidate
from dm_discovery.f_grammar import FCandidate
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest,Halo
from dm_discovery.storage import write_json
from dm_discovery.splitting_domain import endothermic_limit_keV
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]

def cards():
    result={}
    for family,name in [('scalar','S'),('fermion','SS'),('vector','I_S')]:
        row=next(r for r in catalog() if r['family']==family and r['old_name']==name)
        for branch,delta in [('elastic',0.),('endo',300.)]:
            label=family+'_'+branch
            point=ParameterPoint(label='a0',mass_GeV=1000.,splitting_coordinate=delta/endothermic_limit_keV(1000.,Halo()),
                selected=[dict(tensor_id=row['id'],degree=0,proton0=1.,neutron0=1.,proton1=0.,neutron1=0.)])
            result[label]=materialize_point(point,dict(policy=dict(family=family,branch=branch,allowed=[row],forced_support=None)),label,'Fixed O1-density control, no structure/parameter search')
    snapshot=json.loads((ROOT/'benchmarks/model_ranking_20261024/cluster_snapshot.json').read_text())
    row=next(r for r in snapshot['runs']['D']['rounds'] if r['round']==14)
    best=row['winners']['q']
    card=FCandidate.model_validate(best['card'])
    result['historical_D14']=UnifiedCandidate(id='historical_D14',family='fermion',amplitude_json=card.model_dump_json(),rationale='Frozen historical diagnostic, never supplied to the search provider')
    return result,best

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    source=source_fingerprint(ROOT);v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if v['status']!='passed' or v['source_hash']!=source:raise ValueError('Full current-source validation required')
    a.output.mkdir(parents=True,exist_ok=False);items,old=cards()
    protocol=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',
        primary=dict(label='fermion_endo',operator='isoscalar O1',mass_GeV=1000.,delta_keV=300.),
        exact_replay_q_atol=1e-5,equivalent_spin_q_atol=2e-4,
        source_independent_validation=False,official_reproduction=False,global_pvalue=None,
        fixed_parameters=True,physical_parameter_search=False,real_api_calls=0,
        changed=['public EFT2024 quanta moments and all affected detector-dependent templates'],
        unchanged=['events/control counts','nuclear responses','halo','auxiliary measurements','amplitudes','unitarity','profile tolerance'],
        strength_interval='2 delta NLL=2.705543454 threshold proxy only; not a confidence interval or official reproduction')
    write_json(a.output/'protocol.json',protocol);write_json(a.output/'fixed_cards.json',{k:x.model_dump(mode='json') for k,x in items.items()})
    summaries={};contracts={};fitted={}
    for response in ('legacy_moments','eft2024_moments'):
        out=a.output/response;out.mkdir()
        cfg=JointConfig(arm='C',theory_scope='three_spin_contact',detector_response=response,point_budget=100)
        rt=runtime_config(cfg);ledger=JointLedger(out,rt);ev=ThreeSpinEvaluator(ROOT,rt,ledger)
        contracts[response]=ev.contract;write_json(out/'contract.json',ev.contract);rows={};history=[]
        for label,item in items.items():
            result=ev.evaluate(item,item.card());write_json(out/(label+'.json'),result)
            row={k:result.get(k) for k in ('status','q','reward','reference_selected_count','selected_signal_count','amplitude_scale','fitted_partial_wave','failure_class','reason')}
            if result['status']=='scored':
                raw=json.loads((out/result['fit_feedback_ref']['path']).read_text())['value']
                row.update(fit_feedback_summary=raw['fit_feedback']['summary'],profile=raw['fit']['profile_diagnostics'])
                science=next(x for x in raw['fit_feedback']['samples'] if x['name']=='science')
                row['anomalous_cell']={k:science[k][888] for k in ('observed','expected','expected_null','delta_q')}
                if label=='fermion_endo':fitted[response]=(ev,item,result,ledger)
                if label!='historical_D14':
                    name={'scalar':'S','fermion':'SS','vector':'I_S'}[item.family]
                    entry=next(r for r in catalog() if r['family']==item.family and r['old_name']==name)
                    pp=ParameterPoint(**parameters(item.card(),[dict(tensor_id=entry['id'],degree=0)],'a0'))
                    selected=pp.model_dump(mode='json')['selected'];branch=label.split('_')[-1];sid=structure_id(branch,pp);index=len(history)+1
                    point=point_record(0,index,item,item.optimizer_coordinates()[0],result,selected,branch,sid,'agent','a0')
                    write_json(out/f'points/{index:04d}.json',[point])
                    history.append(dict(round=index,candidate_id=item.id,family=item.family,branch=branch,selected=selected,
                        best=result,best_q=result,best_reward=result,structure_id=sid,failures=[],
                        points_ref=dict(path=f'points/{index:04d}.json',hash=digest([point])),outcome_counts={'scored':1},
                        policy=dict(phase='fixed_control',exploration=True)))
            rows[label]=row;write_json(out/'progress.json',rows)
            print(json.dumps(dict(response=response,control=label,**{k:row[k] for k in ('status','q','selected_signal_count','reason')})),flush=True)
        summaries[response]=rows
        # Check the actual full-feedback context node; stop BEFORE any proposal
        # or additional physical point. All real bin maps must fit untruncated.
        inv=json.loads((ROOT/'benchmarks/ABCD_three_spin_20261025/inventory_release/matching_inventory.json').read_text())
        context_checks=[]
        for arm in ('B','C'):
            cc=cfg.model_copy(update=dict(arm=arm))
            context_out=out/('context_'+arm);context_out.mkdir()
            # References remain relative to the same ledger/result directory.
            graph=build_graph(ROOT,cc,out,inv,ledger,ev,MockProvider()).compile()
            index=7 if arm=='B' else 8
            state=graph.invoke(dict(round=index,memory=history),interrupt_after=['context'])
            ctx=state['context'];assert ctx['fit_diagnostics'] and ctx['parameter_memory']
            assert ctx['memory_selection']['diagnostic_complete']
            context_checks.append(dict(arm=arm,context_bytes=len(json.dumps(ctx,allow_nan=False,separators=(',',':')).encode()),
                full_bin_feedback=True,scored_spins=sorted({p['family'] for p in ctx['parameter_memory'] if p['status']=='scored'})))
        write_json(out/'real_feedback_checks.json',context_checks)
        # A small profile scan for the official fixed (mass,delta,O1) channel.
        if response in fitted:
            _,item,result,_=fitted[response];tensor,_,_=ev.forwards['fermion'](item.card())
            eng=ev.exp.make(tensor,rt.background);best=result['fit'];cache={result['selected_signal_count']:best['nll']}
            def fn(mu):
                if mu not in cache:
                    f=ev.profile(eng,{'signal_strength':mu},dict(best['parameters'],signal_strength=mu),'fixed_O1_strength_'+str(mu));cache[mu]=f['evaluation']['nll']
                return 2*(cache[mu]-best['nll'])-2.705543454095404
            mu=result['selected_signal_count'];hi=max(4.,mu+3)
            while fn(hi)<0:
                hi*=2
                if hi>100:raise ArithmeticError('No bounded upper crossing')
            upper=brentq(fn,mu,hi,xtol=.001,rtol=1e-5,maxiter=20)
            rows['fixed_O1_profile_proxy']=dict(selected_yield_upper=float(upper),threshold=2.705543454095404,
                calibrated=False,points=[dict(selected_yield=k,delta_nll=val-best['nll']) for k,val in sorted(cache.items())])
        write_json(out/'summary.json',dict(rows=rows,counters=ledger.counters(),null=ev.null['evaluation']['nll'] if ev.null else None))
    assert contracts['legacy_moments']['event_hash']==contracts['eft2024_moments']['event_hash']
    assert contracts['legacy_moments']['contact_nuclear_response']==contracts['eft2024_moments']['contact_nuclear_response']
    tests=[]
    for response,rows in summaries.items():
        for branch in ('elastic','endo'):
            points=[rows[f+'_'+branch] for f in ('scalar','fermion','vector')]
            error=max(p['q'] for p in points)-min(p['q'] for p in points) if all(p['status']=='scored' for p in points) else None
            tests.append(dict(check='equivalent_O1_spin_profiles',response=response,branch=branch,q_range=error,
                passed=error is not None and error<protocol['equivalent_spin_q_atol']))
    replay=summaries['legacy_moments']['historical_D14']
    error=None if replay['q'] is None else abs(replay['q']-old['q'])
    tests.append(dict(check='legacy_D14_replay',q_error=error,passed=error is not None and error<protocol['exact_replay_q_atol']))
    result=dict(protocol,status='passed_finite_forward_checks' if all(x['passed'] for x in tests) else 'checks_failed',
        dataset_hash=contracts['eft2024_moments']['dataset_hash'],event_hash=contracts['eft2024_moments']['event_hash'],
        contracts=contracts,rows=summaries,checks=tests,
        response_band_checks=json.loads((ROOT/'benchmarks/ABCD_three_spin_20261025/response_band_diagnostics.json').read_text()),
        official_ER_tail_reproduced=False,official_likelihood_reproduced=False)
    write_json(a.output/'summary.json',result);print(json.dumps(dict(status=result['status'],checks=tests)),flush=True)
    if result['status']=='checks_failed':raise SystemExit(1)

if __name__=='__main__':main()
