"""Finalist robustness, restart and independent numerical review; no new search."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
import numpy as np
from scipy.special import logsumexp
from dm_discovery.spin_zero import ScalarCandidate,scalar_recoil_rate
from dm_discovery.spin_comparison import replace_signal,make_candidate
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_nuclear import recoil_rate,write
from dm_discovery.f_energy import aggregate
from spin_zero_comparison_20261015 import Study,ROOT

def run(out):
    s=Study(out,existing=True);target=s.out/'review';target.mkdir(exist_ok=False)
    summaries=[r for r in s.results if r['key'].startswith('observed/')]
    best={str(spin):max((r for r in summaries if r['spin']==spin and r['best']),key=lambda r:r['best']['result']['reward']) for spin in (0,.5)}
    checks=[];robust=[];counterparts=[]
    observed_null=json.loads((s.out/'observed/null.json').read_text())
    for label,row in best.items():
        result=row['best']['result'];card=(ScalarCandidate if row['spin']==0 else FCandidate).model_validate(result['candidate'])
        signal,fwd,weights=s.forward(card);e=s.experiment.make(signal);replace_signal(e,signal,result['signal_upper_from_unitarity'])
        warm=dict(result['fit']['evaluation']['parameters']);warm['signal_strength']=min(.3,e.upper[e.index['signal_strength']]);warm['gain1_z']+=.2;warm['gain2_z']-=.2
        fit=s.profile(e,'review/restart_'+label,warm=warm);err=abs(fit['evaluation']['nll']-result['fit']['evaluation']['nll'])
        checks.append(dict(test='restart',spin=row['spin'],error=err,tolerance=1e-3,passed=err<1e-3))
        # Independent composite trapezoid sequence; does not reuse Gauss nodes
        # or the endpoint-splitting routine used in production.
        rate=scalar_recoil_rate if row['spin']==0 else recoil_rate
        references=[]
        for step in (.125,.0625):
            energy=np.arange(1,700+step/2,step);w=np.full(len(energy),step);w[[0,-1]]/=2
            rr=rate(card,energy,s.forward.bank);re=aggregate(s.forward.grid,energy,w,rr);references.append(re)
        norm=weights@s.forward.acceptance;err=float(abs(weights-references[-1])@s.forward.acceptance/norm)
        refinement=float(abs(references[-1]-references[0])@s.forward.acceptance/norm)
        checks.append(dict(test='independent_trapezoid',spin=row['spin'],error=err,reference_refinement=refinement,tolerance=1e-4,passed=err<1e-4 and refinement<1e-4))
        # Direct log-sum folding and probability comparison at off-grid gains.
        direct,_,_=s.forward(card,direct=True)
        for gain in ((.31,-.72),(-1.15,.41)):
            p,_=signal.evaluate(gain);r,_=direct.evaluate(gain);p/=p.sum();r/=r.sum();err=float(abs(p-r).sum())
            checks.append(dict(test='direct_response',spin=row['spin'],gains=gain,error=err,tolerance=1e-10,passed=err<1e-10))
        en=s.experiment.make(signal,'joint_SM');null=s.profile(en,'review/joint_null_'+label,{'signal_strength':0.},result['fit']['evaluation']['parameters'])
        final=s.final(en,card,'review/joint_spin'+label,null,row['family'],null['evaluation']['parameters'])
        robust.append(dict(spin=row['spin'],scenario='joint_SM',result=final,null=null))
        checks.append(dict(test='joint_SM_finalist_scored',spin=row['spin'],passed=final.get('reward') is not None))
        # Shared leading-response families must be compared at identical physical
        # parameters, not only at whichever points finite DE happened to visit.
        if row['family']!='mixed':
            other=.5 if row['spin']==0 else 0
            equivalent=make_candidate(other,row['family'],row['best']['x'])
            other_signal,_,other_weights=s.forward(equivalent)
            relative=float(abs(other_weights-weights)@s.forward.acceptance/norm)
            ee=s.experiment.make(other_signal)
            paired=s.final(ee,equivalent,'review/counterpart_of_'+label,observed_null,row['family'],result['fit']['evaluation']['parameters'])
            qerror=abs(paired['q']-result['q']) if paired.get('q') is not None else float('inf')
            checks.append(dict(test='same_parameter_other_spin',spin=row['spin'],rate_relative_error=relative,
                rate_tolerance=1e-10,q_error=qerror,q_tolerance=2e-3,passed=relative<1e-10 and qerror<2e-3 and paired.get('reward') is not None))
            counterparts.append(dict(source_spin=row['spin'],other_spin=other,family=row['family'],result=paired))
        # Save human-readable rates and selected observable histograms, including
        # the amplitude normalization actually fitted to the data.
        energy=np.linspace(1,700,1400);spectrum=rate(card,energy,s.forward.bank)
        scale=result['selected_signal_count']/fwd['reference_selected_count'];spectrum*=scale
        gains=[result['fit']['evaluation']['parameters'][n] for n in ('gain1_z','gain2_z')]
        p,_=signal.evaluate(gains);p=p/p.sum()*result['selected_signal_count']
        np.savez_compressed(target/f'best_spin{label}.npz',energy=energy,rate=spectrum,selected=p,weights=weights*scale)
    # Historical winner: re-evaluate, never copy its old NLL or acceptance score.
    card=FCandidate.model_validate_json((ROOT/'benchmarks/f_de_metadata_verified_20261013/candidate_01/candidate.json').read_text())
    signal,_,_=s.forward(card);e=s.experiment.make(signal)
    null=json.loads((s.out/'observed/null.json').read_text())
    old=s.final(e,card,'review/historical_A14',null,'density',null['evaluation']['parameters'])
    checks.append(dict(test='historical_A14_scored',passed=old.get('reward') is not None))
    write(target/'checks.json',checks);write(target/'robustness.json',robust);write(target/'best.json',best);write(target/'counterparts.json',counterparts)
    write(target/'summary.json',dict(status='passed' if all(c['passed'] for c in checks) else 'failed',checks=len(checks),
        historical_A14=old,robustness=[dict(spin=r['spin'],q=r['result'].get('q')) for r in robust],
        profile_starts=len(s.profiles),full_physics_audits=len(s.audits),DE_calls=s.de_calls))
    if not all(c['passed'] for c in checks):raise ArithmeticError('Review requires investigation')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
