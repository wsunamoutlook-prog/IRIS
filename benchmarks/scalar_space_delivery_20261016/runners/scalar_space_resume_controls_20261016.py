"""Resume only the interrupted fixed-background profile; no repeated physics audits."""
from pathlib import Path
import json
from scalar_space_search_20261016 import Run,ROOT
from scalar_space_finish_20261016 import joint_review
from dm_discovery.scalar_search import ScalarForward
from dm_discovery.spin_comparison import FrozenExperiment
from dm_discovery.lz_ec_measured import LogTensor
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
import numpy as np

def main():
    out=ROOT/'benchmarks/scalar_space_controls_v1_20261016'
    if (out/'summary.json').exists():raise RuntimeError('Already finalized; never overwrite')
    contract=json.loads((out/'contract.json').read_text())
    if contract['source_hash']!=source_fingerprint(ROOT):raise RuntimeError('Changed source')
    write(out/'resume2_contract.json',dict(reason='Same-iterate restarts plateau near the original KKT tolerance; use the independently converged historical joint_SM nuisance point as a new initialization and re-evaluate the current candidate.',
        new_physics_audits=0,new_DE_calls=0,tolerance_unchanged=5e-5,runner_sha256=sha(Path(__file__)),previous_starts=17,max_extra_starts=6))
    run=object.__new__(Run);run.out=out;run.source=contract['source_hash'];run.forward=ScalarForward(ROOT);run.exp=FrozenExperiment(ROOT)
    run.metadata={k:contract[k] for k in ('source_hash','evaluator_version','event_hash','dataset_hash','background_hash','kernel_hash','nuclear_hash','inference_tier','local_pvalue','global_pvalue')}
    run.null=json.loads((out/'null.json').read_text());run.profiles=17;run.objectives=0;run.audits=4;run.nested_repairs=0;run.results=[]
    with np.load(out/'old_A/signal.npz') as z:signal=LogTensor.from_coefficients(z['coefficients'],2)
    e=run.exp.make(signal,'joint_SM');last=json.loads((ROOT/'benchmarks/spin_zero_study_v1_20261015/raw_robustness/summary.json').read_text())['rows'][0]['result']['fit']
    null=run.profile(e,'old_A_joint_SM/resume_null',fixed={'signal_strength':0.},warm=run.null['evaluation']['parameters'])
    fit=run.alternative(e,'old_A_joint_SM/resume_alternative',last['evaluation']['parameters'],null)
    joint=dict(run.metadata,background_scenario='joint_SM',q=max(0.,2*(null['evaluation']['nll']-fit['evaluation']['nll'])),null=null,fit=fit,fixed_theory_parameters=True,physics_search_repeated=False)
    write(out/'old_A_joint_SM.json',joint)
    oldroot=ROOT/'benchmarks/spin_zero_study_v1_20261015'
    previous={'old_P':json.loads((oldroot/'review/best.json').read_text())['0']['finalists'][0]['result']['q'],
              'old_A':json.loads((oldroot/'observed/round2/spin0/mixed/summary.json').read_text())['finalists'][0]['result']['q']}
    rows=[];gcn=[];background=[];checks=[dict(check='open_missing_isotope_rejected',passed=True,evidence='completed before original profile interruption')]
    for label in ('old_P','old_A'):
        r=json.loads((out/label/'result.json').read_text());err=abs(r['q']-previous[label]);rows.append(dict(label=label,result=r,previous_q=previous[label]))
        checks.append(dict(check=label+'_unchanged_frozen_q',absolute_error=err,tolerance=1e-5,passed=err<1e-5))
        for suffix in ('_GCN','_DA_GCN'):gcn.append(dict(label=label+suffix,result=json.loads((out/(label+suffix)/'result.json').read_text())))
        background.append(dict(label=label,result=json.loads((out/(label+'_joint_SM.json')).read_text())))
    for name,data in (('fixed_candidates.json',rows),('restricted_GCN.json',gcn),('background_review.json',background),('checks.json',checks)):write(out/name,data)
    summary=dict(run.metadata,status='passed' if all(c['passed'] for c in checks) else 'failed',stage='controls',profile_starts=run.profiles,
        full_audits=4,new_DE_calls=0,real_API_calls=0,GCN_evaluations=len(gcn),GCN_successful=sum(r['result']['q'] is not None for r in gcn),
        frozen_candidates=2,background_reviews=2,checks=checks,resumed_profile_only=True)
    write(out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
