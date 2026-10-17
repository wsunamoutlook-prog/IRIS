"""Response anchor, MC-repeat and focused-bin checks after the first 2-D study.

This is explicitly a follow-up, not a retrospectively predeclared first run.
No statistical calibration toys or theory search.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import numpy as np
from lz_2d_fixed_model import fit_case,write,ROOT
from dm_discovery.lz_2d_approx import MomentResponse,templates,X_EDGES,Y_EDGES
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.search import source_fingerprint,snapshot_sources

def finish_summary(out,baseline,source,seed,anchor,fine,*,recovered=False):
    target=out/'summary.json'
    if target.exists():raise FileExistsError('Never overwrite a completed followup')
    path=ROOT/baseline/'finer_binning/summary.json'
    first=json.loads(path.read_text())
    fine=dict(fine)
    fine['q0_difference_from_first_refinement']=abs(fine['q0']-first['q0'])
    fine['passed_second_refinement']=fine['q0_difference_from_first_refinement']<=.5
    write(target,dict(status='followup_completed_with_explicit_limitations',source_hash=source,
        inference_tier='approximate_recast',independent_mc_repeat=seed,efficiency_anchor_cases=anchor,
        focused_binning=fine,baseline=str(baseline),official_reproduction=False,local_pvalue=None,global_pvalue=None,
        summary_only_recovery=recovered,baseline_summary_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        statistical_calibration_toys=0,llm_calls=0))
    print(json.dumps(dict(status='followup_completed',seed_repeat=seed['passed'],focused_q0=fine['q0'])))

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--baseline',default='benchmarks/lz_2d_background_study_20261010')
    p.add_argument('--summarize-existing',action='store_true',
        help='Only assemble a missing top-level summary from completed immutable fits')
    a=p.parse_args()
    source=source_fingerprint(ROOT);v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if v['status']!='passed' or v['source_hash']!=source:raise ValueError('Validate first')
    baseline=ROOT/a.baseline/'finer_binning/summary.json'
    if not baseline.is_file():raise ValueError('Complete the baseline refinement before this followup')
    out=ROOT/a.output
    if a.summarize_existing:
        if not (out/'source_snapshot_manifest.json').is_file():raise ValueError('Missing original source provenance')
        snapshot_sources(ROOT,out)  # verify archived contents/hash; do not replace it
        anchor=[]
        for width in [5,10,20]:
            path=out/f'anchor_width_{width}'
            record=json.loads((path/('summary.json' if (path/'summary.json').exists() else 'failure.json')).read_text())
            record['anchors_used_as_inputs_not_validation']=True;anchor.append(record)
        seed=json.loads((out/'independent_mc_repeat.json').read_text())
        fine=json.loads((out/'focused_finer_binning/summary.json').read_text())
        shutil.copy2(__file__,out/'summary_assembly.py')
        finish_summary(out,a.baseline,source,seed,anchor,fine,recovered=True)
        return
    out.mkdir(exist_ok=False,parents=True);snapshot_sources(ROOT,out)
    shutil.copy2(__file__,out/Path(__file__).name)
    shutil.copy2(ROOT/'benchmarks/lz_2d_fixed_model.py',out/'lz_2d_fixed_model.py')
    write(out/'followup_protocol.json',dict(reason='First study failed detector-efficiency and binning checks.',
        new_efficiency='Gaussian-CDF turn-on/off; textual 50pct anchors 5.4/269.9 keV and .96 plateau are INPUTS.',
        widths_keV=[5,10,20],widths_status='assumptions, not calibration measurements',
        anchor_policy='No use of published coupling limit to tune response.',
        unresolved_shape_policy='Compute conditional Gaussian tails in log space; fail if no finite log normalization exists.',
        focused_bins='Subdivide S1>=300 into four; lower S1 into two; refine logS2>=3.75 to .00625.',
        fixed_er_partition=X_EDGES.tolist(),seed_repeat_signal_L1_tolerance=.02,
        local_pvalue=None,global_pvalue=None))
    data=load_observations(ROOT/DEFAULT_ARCHIVE)
    bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    r=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    r2=MomentResponse(ROOT/'benchmarks/lz_2d_response_seed2_20261010')
    one=templates(r);two=templates(r2)
    seed=dict(signal_L1_difference=float(abs(one['signal']-two['signal']).sum()),
        count_relative_difference=float(abs(one['selected_signal_at_lambda_0p01']/two['selected_signal_at_lambda_0p01']-1)),
        response1_sha256=r.sha256,response2_sha256=r2.sha256,
        quanta_draws_total=r.manifest['quanta_calls']+r2.manifest['quanta_calls'],
        calibration_toys=0)
    seed['passed']=seed['signal_L1_difference']<=.02
    write(out/'independent_mc_repeat.json',seed)
    anchor=[]
    for width in [5.,10.,20.]:
        path=out/f'anchor_width_{int(width)}'
        try:
            s,t=fit_case(data,bg,r,path,efficiency_model='published_anchors',high_efficiency_width=width)
            s['anchors_used_as_inputs_not_validation']=True
            s['efficiency_per_energy_unresolved_bound']=t['unresolved_efficiency_per_energy_bound']
            anchor.append(s)
        except (ValueError,ArithmeticError) as e:
            failure=dict(status='unsupported_or_failed',width_keV=width,reason=str(e),nll=None)
            path.mkdir(exist_ok=True);write(path/'failure.json',failure);anchor.append(failure)
    x=[]
    for lo,hi in zip(X_EDGES[:-1],X_EDGES[1:]):
        x.extend(np.linspace(lo,hi,5 if lo>=300 else 3)[:-1])
    x=np.r_[x,600.];y=np.unique(np.r_[np.linspace(2.75,3.75,41),np.linspace(3.75,4.15,65)])
    fine,t=fit_case(data,bg,r,out/'focused_finer_binning',interval=False,
        x_edges=x,y_edges=y,er_partition_edges=X_EDGES)
    finish_summary(out,a.baseline,source,seed,anchor,fine)

if __name__=='__main__':main()
