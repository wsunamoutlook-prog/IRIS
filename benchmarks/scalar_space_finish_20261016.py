"""Bounded fixed-candidate review, separate from the 45-cell DE search."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
import numpy as np
from scalar_space_search_20261016 import Run,ROOT
from scalar_closed_xe_20261016 import Forward as GCNForward,closure,rate as gcn_rate
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm,matching_check,unitarity_check,rate
from dm_discovery.spin_comparison import make_candidate,replace_signal
from dm_discovery.f_grammar import Expression
from dm_discovery.f_nuclear import write,sha
from dm_discovery.lz_ec_measured import LogTensor

def convert(old):
    terms=tuple(ScalarTerm(direction=b.direction,proton=b.proton,neutron=b.neutron) for b in old.blocks
                if b.proton.polynomial() or b.neutron.polynomial())
    return ScalarSpace(name=old.name,species='complex_transition' if old.delta_keV else 'complex_elastic',
       mass_GeV=old.mass_GeV,delta_keV=old.delta_keV,reference_GeV=old.reference_GeV,
       coefficient_GeV_minus2=old.coefficient_GeV_minus2,terms=terms)

def fixed_gcn(run,forward,c,label,physics=None):
    path=run.out/label;path.mkdir(parents=True,exist_ok=False)
    write(path/'candidate.json',c.model_dump(mode='json'))
    try:
        if physics is None:
            run.audits+=1;physics=(matching_check(c),unitarity_check(c))
        match,wave=physics;signal,audit,w=forward(c);count=audit['reference_selected_count']
        limit=(.5/wave['largest'])**2*count if wave['largest'] else 100.
        replace_signal(run.engine,signal,limit);fit=run.alternative(run.engine,label,dict(run.null['evaluation']['parameters'],signal_strength=min(.5,limit)),run.null)
        mu=fit['evaluation']['parameters']['signal_strength'];q=max(0.,2*(run.null['evaluation']['nll']-fit['evaluation']['nll']));scale=np.sqrt(mu/count)
        result=dict(run.metadata,status='scored_fixed_GCN_pilot',q=q,reward=None,fit=fit,
            coefficient_GeV_minus2=float(c.coefficient_GeV_minus2*scale),selected_signal_count=mu,
            fitted_partial_wave=float(wave['largest']*scale),candidate=c.model_dump(mode='json'),
            forward=audit,nuclear_hash=forward.bank.hash,search_candidate=False,complete_scalar_search=False)
        if result['fitted_partial_wave']>.5*(1+1e-10):raise ArithmeticError('Fitted partial wave exceeds bound')
        write(path/'matching.json',match);write(path/'unitarity.json',wave)
        np.savez_compressed(path/'signal.npz',coefficients=signal.coefficients,weights=w)
    except (ValueError,ArithmeticError,NotImplementedError) as exc:
        result=dict(run.metadata,status='unresolved_GCN_pilot',q=None,reward=None,reason=str(exc))
    write(path/'result.json',result);return result

def joint_review(run,signal_path,label,warm):
    with np.load(signal_path) as z:signal=LogTensor.from_coefficients(z['coefficients'],2)
    primary=json.loads((signal_path.parent/'result.json').read_text());wave=json.loads((signal_path.parent/'unitarity.json').read_text())
    upper=(.5/wave['largest'])**2*primary['forward']['reference_selected_count'] if wave['largest'] else 100.
    e=run.exp.make(signal,'joint_SM');replace_signal(e,signal,upper)
    null=run.profile(e,label+'/null',fixed={'signal_strength':0.},warm=warm)
    try:
        fit=run.alternative(e,label+'/alternative',dict(null['evaluation']['parameters'],signal_strength=.8),null)
    except ArithmeticError as exc:
        if str(exc)!='Unresolved nuisance profile':raise
        prior=ROOT/'benchmarks/scalar_space_controls_v1_20261016/old_A_joint_SM.json'
        if not prior.exists():raise
        restart=json.loads(prior.read_text())['fit']['evaluation']['parameters']
        fit=run.alternative(e,label+'/independent_warm_restart',restart,null)
    result=dict(run.metadata,background_scenario='joint_SM',q=max(0.,2*(null['evaluation']['nll']-fit['evaluation']['nll'])),
        null=null,fit=fit,fixed_theory_parameters=True,physics_search_repeated=False)
    result.update(nuclear_hash=primary['forward']['nuclear_bank_hash'],dataset_hash=e.dataset_hash,
        fitted_partial_wave=float(wave['largest']*np.sqrt(fit['evaluation']['parameters']['signal_strength']/primary['forward']['reference_selected_count'])))
    write(run.out/(label+'.json'),result);return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',choices=['controls','leaders'],required=True);a=p.parse_args()
    scan=ROOT/'benchmarks/scalar_space_search_v1_20261016'
    if a.stage=='leaders' and not (scan/'summary.json').exists():raise ValueError('Finish and preserve bounded scan before selecting leaders')
    run=Run(a.output);write(run.out/'review_contract.json',dict(stage=a.stage,runner_sha256=sha(Path(__file__)),
        max_additional_physics_audits=4 if a.stage=='controls' else 3,max_new_DE_calls=0,
        GCN_only_fixed_points=True,raw_q_not_spin_evidence=True,local_pvalue=None,global_pvalue=None))
    rows=[];gcn=[];background=[];checks=[]
    if a.stage=='controls':
        oldroot=ROOT/'benchmarks/spin_zero_study_v1_20261015';reference=[
           ('old_P','pseudoscalar',json.loads((oldroot/'review/best.json').read_text())['0']['finalists'][0]),
           ('old_A','mixed',json.loads((oldroot/'observed/round2/spin0/mixed/summary.json').read_text())['finalists'][0])]
        forward=GCNForward(ROOT,ROOT/'benchmarks/scalar_closed_xe_bank_v1_20261016')
        # Explicit negative test: the same bank must reject an open missing isotope.
        bad=ScalarSpace(name='missing',mass_GeV=1000,delta_keV=200,species='complex_transition',terms=(ScalarTerm(direction='DA'),))
        try:closure(bad)
        except NotImplementedError:checks.append(dict(check='open_missing_isotope_rejected',passed=True))
        else:raise AssertionError('Missing isotope was silently omitted')
        for label,family,old in reference:
            c=convert(make_candidate(0,family,old['x']));support=tuple(t.direction for t in c.terms)
            result=run.final(c,label,support,'endothermic',old['result']['fit']['evaluation']['parameters'] if 'fit' in old['result'] else run.null['evaluation']['parameters'])
            if result['status']!='scored':raise ArithmeticError('Old control failed new evaluator: '+str(result))
            error=abs(result['q']-old['result']['q']);checks.append(dict(check=label+'_unchanged_frozen_q',absolute_error=error,tolerance=1e-5,passed=error<1e-5))
            rows.append(dict(label=label,result=result,previous_q=old['result']['q']))
            physics=(json.loads((run.out/label/'matching.json').read_text()),json.loads((run.out/label/'unitarity.json').read_text()))
            gcn.append(dict(label=label+'_GCN',result=fixed_gcn(run,forward,c,label+'_GCN',physics)))
            da=c.model_copy(update={'name':label+'_DA','terms':(ScalarTerm(direction='DA'),)})
            gcn.append(dict(label=label+'_DA_GCN',result=fixed_gcn(run,forward,da,label+'_DA_GCN')))
            background.append(dict(label=label,result=joint_review(run,run.out/label/'signal.npz',label+'_joint_SM',result['fit']['evaluation']['parameters'])))
    else:
        allrows=json.loads((scan/'results.json').read_text())
        for branch in ('elastic','endothermic','exothermic'):
            eligible=[r for r in allrows if r['branch']==branch and r['best'] and r['best']['status']=='scored']
            if not eligible:continue
            best=max(eligible,key=lambda r:r['best']['q']);c=ScalarSpace.model_validate(best['best']['candidate']);label='leader_'+branch
            result=run.final(c,label,tuple(best['support']),branch,best['best']['fit']['evaluation']['parameters'])
            if result['status']!='scored':raise ArithmeticError('Leader failed independent final check')
            qerr=abs(result['q']-best['best']['q']);checks.append(dict(check=label+'_current_evaluator',absolute_error=qerr,tolerance=1e-5,passed=qerr<1e-5))
            rows.append(dict(label=label,result=result,scan_key=best['key'],scan_source=best['best']['source_hash']))
            # Different nuisance initialization: independently profile from null.
            with np.load(run.out/label/'signal.npz') as z:signal=LogTensor.from_coefficients(z['coefficients'],2)
            wave=json.loads((run.out/label/'unitarity.json').read_text())
            upper=(.5/wave['largest'])**2*result['forward']['reference_selected_count'] if wave['largest'] else 100.
            replace_signal(run.engine,signal,upper)
            restart=run.alternative(run.engine,label+'/restart',dict(run.null['evaluation']['parameters'],signal_strength=.1),run.null)
            delta=abs(restart['evaluation']['nll']-result['fit']['evaluation']['nll'])
            checks.append(dict(check=label+'_null_restart',absolute_nll_difference=delta,tolerance=1e-5,passed=delta<1e-5))
            background.append(dict(label=label,result=joint_review(run,run.out/label/'signal.npz',label+'_joint_SM',result['fit']['evaluation']['parameters'])))
    for n,r in (('fixed_candidates.json',rows),('restricted_GCN.json',gcn),('background_review.json',background),('checks.json',checks)):write(run.out/n,r)
    summary=dict(run.metadata,status='passed' if all(x['passed'] for x in checks) else 'failed',stage=a.stage,
          profile_starts=run.profiles,full_audits=run.audits,new_DE_calls=0,real_API_calls=0,
          GCN_evaluations=len(gcn),GCN_successful=sum(r['result']['q'] is not None for r in gcn),
          frozen_candidates=len(rows),background_reviews=len(background),checks=checks)
    write(run.out/'summary.json',summary);print(json.dumps(summary,indent=2))
    if summary['status']!='passed':raise SystemExit(1)
if __name__=='__main__':main()
