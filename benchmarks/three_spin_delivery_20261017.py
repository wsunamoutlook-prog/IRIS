"""Generate tables/report/figure from immutable run products, never hand rank."""
from pathlib import Path
import argparse,json,csv,hashlib,tarfile
from collections import Counter
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery.f_grammar import Expression

ROOT=Path(__file__).resolve().parents[1]
BRANCHES=('elastic','endothermic','exothermic')

def read(path):return json.loads(Path(path).read_text())
def table(path,rows):
    with Path(path).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main(out,first,last):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);runs=[Path(first),Path(last)]
    all_rows=[];counts=Counter();failures=Counter();versions={};profiles=[]
    for run in runs:
        summary=read(run/'summary.json')
        if summary['status']!='completed':raise ValueError('Incomplete run')
        call_ids=[];reservation_ids=[]
        for k in ('DE_objective_calls','nuisance_profile_starts','full_audits','real_API_calls','toys'):counts[k]+=summary[k]
        versions[summary['evaluator_version']]=summary['source_hash']
        profiles.extend(json.loads(x) for x in (run/'profiles.jsonl').read_text().splitlines())
        if summary.get('additional_profile_log'):
            profiles.extend(json.loads(x) for x in Path(summary['additional_profile_log']).read_text().splitlines())
        for f in run.glob('round*/spin*/trials.jsonl'):
            for line in f.read_text().splitlines():
                t=json.loads(line);counts['logged_DE_trials']+=1
                call_ids.append(t['global_call'])
                if t['q'] is None:failures[t['reason']]+=1
                else:counts['valid_screening_evaluations']+=1
        for f in run.glob('round*/spin*/reservations.jsonl'):
            reservation_ids.extend(json.loads(line)['global_call'] for line in f.read_text().splitlines())
        expected=list(range(1,summary['DE_objective_calls']+1))
        if sorted(call_ids)!=expected or sorted(reservation_ids)!=expected:raise ValueError('Incomplete or duplicated DE ledger')
        for r in read(run/'results.json'):
            b=r['best']
            if not b:raise ValueError('No audited finalist for '+r['key'])
            all_rows.append(dict(run=str(run.relative_to(ROOT)) if run.is_absolute() else str(run),round=r['round'],spin=r['spin'],
                branch=r['branch'],q=b['q'],mass_GeV=b['candidate']['mass_GeV'],delta_keV=b['candidate']['delta_keV'],
                selected_signal_count=b['selected_signal_count'],coefficient_GeV_minus2=b['coefficient_GeV_minus2'],
                fitted_partial_wave=b['fitted_partial_wave'],nr_remainder=b['nr_error'],fold_error=b['fold_error'],
                DE_converged=r['DE_converged'],dimension=r['dimension'],source_hash=b['source_hash'],
                evaluator_version=b['evaluator_version'],dataset_hash=b['dataset_hash'],event_hash=b['event_hash'],
                background_hash=b['background_hash'],kernel_hash=b['kernel_hash'],nuclear_hash=b['nuclear_hash'],
                inference_tier=b['inference_tier'],global_pvalue=None))
    retry_dir=ROOT/'benchmarks/three_spin_retries_v1_20261017'
    retries=read(retry_dir/'summary.json')
    if retries['status']!='completed' or retries['ranking_changed']:raise ValueError('Resolve retry ranking before reporting')
    counts['numerical_replays_of_previous_optimizer_failures']=retries['numerical_retries']
    counts['nuisance_profile_starts']+=retries['nuisance_profile_starts']
    counts['full_audits']+=retries['full_audits']
    profiles.extend(json.loads(x) for x in (retry_dir/'profiles.jsonl').read_text().splitlines())
    for key in ('dataset_hash','event_hash','background_hash','kernel_hash','nuclear_hash'):
        if len({r[key] for r in all_rows})!=1:raise ValueError('Changed input '+key)
        if retries[key]!=all_rows[0][key]:raise ValueError('Changed retry input '+key)
    if counts['logged_DE_trials']!=counts['DE_objective_calls']:raise ValueError('Trial/reservation mismatch')
    if len(profiles)!=counts['nuisance_profile_starts']:raise ValueError('Incomplete profile ledger')
    current=read(runs[-1]/'results.json');best=[];amplitudes={};function_rows=[]
    for branch in BRANCHES:
        for spin in (0,.5,1):
            row=next(r for r in current if r['spin']==spin and r['branch']==branch);b=row['best']
            old=max(r['q'] for r in all_rows if r['spin']==spin and r['branch']==branch and r['round']<4)
            r=next(r for r in all_rows if r['spin']==spin and r['branch']==branch and r['round']==4)
            best.append(dict(r,previous_best_q=old,delta_q=r['q']-old))
            amplitudes[f'spin{spin}_{branch}']=dict(candidate=b['candidate'],physical_overall_coefficient_GeV_minus2=b['coefficient_GeV_minus2'],
                selected_signal_count=b['selected_signal_count'],q=b['q'],source_hash=b['source_hash'])
            for block in b['candidate'].get('blocks',b['candidate'].get('terms',[])):
                if block.get('contact'):
                    c=block['contact'];pair=c.get('left','')+c.get('right','')
                    simple=pair in ('AA','AV','VA','VV') and not c.get('momenta') and not c.get('epsilon') and c.get('pairs')==[[0,1]] and not c.get('s_power') and not c.get('t_power') and c.get('h')==1.
                    name=pair+' (regular)' if simple else json.dumps(c,sort_keys=True,separators=(',',':'))
                elif spin==.5:name='A'+str(block['direction']+1)
                elif spin==1:name=block['tensor'] if block['tensor'] in ('JA','JV') else block['tensor']+' times '+block['direction']
                else:name=block['direction']
                f=dict(spin=spin,branch=branch,structure=name,C_GeV_minus2=b['coefficient_GeV_minus2'],Lambda_ref_GeV=b['candidate']['reference_GeV'])
                for n in ('proton','neutron'):
                    for suffix in ('','_imag'):
                        p=Expression.model_validate(block[n+suffix]).polynomial()
                        if any(k not in ((0,0),(1,0)) for k in p):raise ValueError('Unexpected non-linear finalist; do not truncate its F')
                        f[n+suffix+'_constant']=p.get((0,0),0.)
                        f[n+suffix+'_slope_x']=p.get((1,0),0.)
                function_rows.append(f)
    table(out/'all_rounds.csv',all_rows);table(out/'current_comparison.csv',best)
    table(out/'finalist_functions.csv',function_rows)
    write(out/'amplitudes.json',amplitudes);write(out/'unscored_reasons.json',dict(failures))
    # The macOS tar contains AppleDouble metadata and bytecode; compare only
    # actual Python sources/tests, without treating metadata as deleted code.
    changes=[];known=set()
    with tarfile.open(ROOT/'logs/pre_spin1_20261017/source.tar.gz') as archive:
        for member in archive.getmembers():
            path=Path(member.name)
            if not member.isfile() or path.suffix!='.py' or path.name.startswith('._') or path.parts[0] not in ('src','tests'):continue
            known.add(member.name);old=hashlib.sha256(archive.extractfile(member).read()).hexdigest()
            p=ROOT/member.name;new=sha(p) if p.exists() else None
            if old!=new:changes.append(dict(path=member.name,status='modified' if new else 'missing',before=old,after=new))
    for sub in ('src','tests'):
        for p in (ROOT/sub).rglob('*.py'):
            name=str(p.relative_to(ROOT))
            if name not in known and not p.name.startswith('._'):changes.append(dict(path=name,status='added',before=None,after=sha(p)))
    write(out/'source_changes.json',changes)
    latest=read(ROOT/'logs/validation_summary.json');physics=read(ROOT/'benchmarks/vector_physics_final_20261017/summary.json')
    nuclear=read(ROOT/'benchmarks/vector_current_reference_v2_20261017/manifest.json')
    counterparts=read(ROOT/'benchmarks/vector_current_counterparts_v1_20261017/summary.json')
    if any(x['status']!='passed' for x in (latest,physics,nuclear,counterparts)):raise ValueError('Validation incomplete')
    active=source_fingerprint(ROOT)
    if any(x['source_hash']!=active for x in (latest,physics,nuclear,counterparts)):raise ValueError('Stale current validation')
    counts['unscored_DE_evaluations']=sum(failures.values());counts['profile_optimizer_evaluations_logged']=sum(x['calls'] for x in profiles)
    counts['nonconverged_profile_attempts']=sum(not x['converged'] for x in profiles)
    counts['completed_cells']=len(all_rows);counts['independent_physical_structure_count']=None
    counts['physical_function_call_count']=None # Not all nested numerical calls are instrumented.
    write(out/'summary.json',dict(status='collected',source_versions=versions,counts=dict(counts),
        input_hashes={k:best[0][k] for k in ('dataset_hash','event_hash','background_hash','kernel_hash','nuclear_hash')},
        validation=latest,physics_audit=physics,nuclear_reference=nuclear,prior_counterparts=counterparts,numerical_replay=retries,
        all_current_finalists_retain_previous_q_within_1e_minus3=all(r['delta_q']>=-1e-3 for r in best),
        inference_tier='approximate_recast',global_pvalue=None,local_pvalue=None,
        actual_provider_calls=0,full_generic_vector_scoring=False,global_optimum_certified=False))
    colors={0:'#14856B',.5:'#315CC7',1:'#D16D1D'};labels={0:'Spin 0',.5:'Spin 1/2',1:'Spin 1'}
    offsets={0:-.07,.5:0.,1:.07};markers={0:'o',.5:'s',1:'^'}
    fig,axes=plt.subplots(1,3,figsize=(12,4.2),sharey=True)
    for ax,branch in zip(axes,BRANCHES):
        for spin in (0,.5,1):
            rows=sorted((r for r in all_rows if r['spin']==spin and r['branch']==branch),key=lambda r:r['round'])
            ax.plot([r['round']+offsets[spin] for r in rows],[r['q'] for r in rows],'-',marker=markers[spin],color=colors[spin],label=labels[spin],lw=1.4,ms=5,alpha=.85)
        ax.set_title(branch.capitalize());ax.set_xticks([1,2,3,4]);ax.set_xlabel('Finite search round')
        ax.axvspan(3.65,4.35,color='#ddd',alpha=.3);ax.grid(axis='y',alpha=.2);ax.set_ylim(0,10.5)
    axes[0].set_ylabel(r'$q=2[\log {\rm Lik}_{DM}-\log {\rm Lik}_{background}]$')
    axes[0].legend(frameon=False,loc='lower right');fig.suptitle('Frozen LZ conditional likelihood: three alternative DM spins',y=.99)
    fig.text(.5,.025,'Round 4 adds matched transverse currents. Small horizontal offsets separate overlaps; vertical values are unchanged.\nRaw q is not a spin probability or discovery significance.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.16,1,.95));fig.savefig(out/'comparison.png',dpi=170,bbox_inches='tight');plt.close(fig)
    lines=['# Three-spin implementation and finite LZ comparison — 2026-10-17','',
        'The massive spin-one branch is implemented and tested in a declared subspace. '
        'The generic 36-direction amplitude representation is broader than the 14-covariant space '
        'now connected to the nuclear and detector prediction. This is not an exhaustive search of all vector DM theories.','',
        '## Results with the current evaluator','',
        'All rows use the same LZ events, conditional background model, detector kernels and nuclear input bank. '
        'The fourth round adds vector JA/JV and their regular Dirac AA/AV counterparts. '
        'The table reports the best audited points found with a small finite DE budget; mass and splitting are not measurements.','',
        '| Spin | Branch | q | Mass (GeV) | delta (keV) | Selected signal count | Change in q from rounds 1–3 |',
        '|---|---|---:|---:|---:|---:|---:|']
    for r in best:lines.append(f"| {r['spin']} | {r['branch']} | {r['q']:.6f} | {r['mass_GeV']:.3f} | {r['delta_keV']:.3f} | {r['selected_signal_count']:.5f} | {r['delta_q']:+.6f} |")
    lines+=['','Raw q is not a model probability, a calibrated significance, or evidence that the incoming particle has a particular spin. '
        'The searches contain different numbers of coordinates and are not globally optimized. Shared leading NR spectra can give exactly identical LZ predictions across spins. '
        'The earlier consistent-GCN restricted-endothermic results use a different nuclear backend and are not mixed into this frozen-hybrid comparison.','',
        '![Three-spin comparison](comparison.png)','',
        '## Finalist coefficient functions','',
        'The following coefficients multiply the regular construction covariant or the named generic chart direction. '
        'For each row, F_N=C[(a_N+b_N*x)+i(c_N+d_N*x)], with x=-t/Lambda_ref^2 and Lambda_ref=0.25 GeV. '
        'All rows belonging to one finalist are summed. C is the fitted overall normalization; these coordinate values are not independent measured couplings. '
        'A14 denotes the one-based Dirac chart index, not an operator mass dimension. '
        'Machine-readable full precision is retained in `finalist_functions.csv` and the AST cards in `amplitudes.json`.','',
        '| Spin / branch | Covariant | C (GeV^-2) | Proton (a,b,c,d) | Neutron (a,b,c,d) |',
        '|---|---|---:|---|---|']
    for r in function_rows:
        v=lambda n:', '.join(f"{r[n+k]:.6g}" for k in ('_constant','_slope_x','_imag_constant','_imag_slope_x'))
        lines.append(f"| {r['spin']} / {r['branch']} | {r['structure']} | {r['C_GeV_minus2']:.6g} | ({v('proton')}) | ({v('neutron')}) |")
    lines += ['',
        '## What changed','',
        '* Three physical vector polarizations; complete generic 36-column spin chart; stable regular evaluation at degenerate chart points.',
        '* Finite metric/epsilon/Clifford contact grammar through canonical d<=8: 3,984 redundant contractions, not 3,984 independent operators. '
        'Numerical rank 36 and generic-point projection checks do not prove a minimal local SCT quotient.',
        '* Scored vector space: I/R/Q times the four scalar-target covariants, plus JA/JV. '
        'Independent p/n coefficients, complex transition phases, elastic/endothermic/exothermic kinematics, rank-two spin traces and interference are retained.',
        '* Polynomial AST: I, JA and JV admit constant+linear-x dressing at this cutoff; R/Q admit constants. '
        'The general generator accepts finite x,y polynomials subject to derivative grading, but unsupported intrinsic-velocity matching receives no score.',
        '* Necessary finite-energy partial-wave checks include longitudinal modes, quadrature refinement, reconstruction and inverse channels. '
        'They are not a full S-matrix or UV-completion certificate.',
        '* No Lagrangian, experimental observations or background templates were changed. '
        'Old outputs and the 0.16.0 source snapshot remain available. The last round uses 0.16.1.','',
        'The exact source/test changes against the pre-task snapshot are recorded in `source_changes.json`. '
        'The existing scalar/Dirac physics implementations are preserved; the shared folding accepts an explicit rate function, '
        'the standard nuclear contraction accepts spin one, and the evaluator version invalidates previous score identities.','',
        '## Validation and numerical evidence','',
        f"* Latest full regression: {latest['passed']} passed, {latest['failed']} failed, {latest['skipped']} skipped.",
        f"* {physics['cases']} Lorentz/unit checks: maximum spin-summed boost error {physics['max_lorentz_error']:.3g}; dimension-rescaling error {physics['max_dimension_rescaling_error']:.3g}.",
        f"* Full-spin NR comparisons: largest physical-domain amplitude remainder {physics['max_NR_error']:.6g} (tolerance 0.1), scaled remainder {physics['max_scaled_NR_error']:.6g} (tolerance 1e-4).",
        f"* Matched Dirac/vector current priors: {counterparts['cases']} polynomial/complex-coefficient checks over all three branches; maximum relative coefficient error {counterparts['max_relative_error']:.3g}. Different spin traces are intentionally not equated.",
        f"* Independent Fortran reference: {nuclear['reference_comparisons']} comparisons, {nuclear['reference_calls']} process calls in the final reference run; maximum relative error {nuclear['max_relative_error']:.3g}.",
        '  This uses the separately archived dmscatter build with the previously documented O8/O9 isospin-order correction. '
        'The correction, binary/source provenance and original failing comparison remain documented in the reference protocol and prior audit. '
        'It validates the specified one-body model and contraction, not an experimental calibration or a many-body uncertainty bound.',
        '* Finalist signal folding is independently checked with log-sum-exp. Profiled Poisson likelihoods are independently re-evaluated and checked for convergence.',
        f"* Finalist nuisance profiles checked from three fresh starts: maximum q spread {read(runs[-1]/'summary.json')['maximum_recheck_q_spread']:.6g}; required tolerance 0.001.",
        '* The first recheck stopped on an actual KKT failure: lambda_PN had residual 5.3277e-5 against the unchanged 5e-5 gate, '
        'despite an essentially stable NLL. Original failed profiles are preserved. A bounded, curvature-based restart '
        'polishes interior parameters and then reruns the unchanged core convergence/NLL checks. All nine finalists were rechecked uniformly; '
        'neither the likelihood nor the acceptance tolerance was changed. See the recovery directory and `profile_polish.jsonl`.',
        '* Both DE points that originally failed nuisance convergence were separately replayed from their saved coordinates. '
        'They now have converged fits and neither beats the retained finalist. They are two numerical replays, not two new theory proposals; '
        'original unscored entries remain in the DE ledger. See `benchmarks/three_spin_retries_v1_20261017/retries.json`.',
        '* Final reference files: `benchmarks/vector_physics_final_20261017`, `benchmarks/vector_current_reference_v2_20261017`; '
        'the earlier repeated reference is preserved separately and is not counted as new independent coverage.','',
        '## Accounting','']
    for k,v in counts.items():lines.append(f'* {k}: {v}')
    lines+=['','The 21 unscored DE entries describe the original attempts: two optimizer failures were subsequently resolved by the separately counted numerical replays. '
        'Closed/NR-unresolved evaluations remain unscored, not physical exclusions. '
        'Nested physical-function calls are not fully instrumented, so no fabricated physical-call count is supplied. '
        'There were no paid API calls or pseudoexperiments. This was an assistant-designed finite search policy with DE and previous-round memory, not an LLM/RL performance benchmark.','',
        'Policy provenance: in the preserved first run, `contract.json` contains inherited scalar-helper defaults; '
        'the executed three-spin policy is `three_spin_contract.json`, the archived runner and each cell\'s `policy.json`. '
        'In particular, this comparison uses raw q, not the helper\'s scalar complexity penalty. '
        'The follow-up explicitly renames those unused defaults to `scalar_helper_defaults_not_run_policy.json` '
        'and writes the actual policy to `contract.json`. All recorded counts above come from completed-run ledgers.','',
        '## Remaining gaps','',
        '* The complete nuclear matching of all 36 generic directions, all higher-velocity and rank-two currents, and a minimal local-module completeness proof are not finished.',
        '* Real/self-conjugate vector crossing sectors, coupled dark-state populations, and general vector pole/loop constructions are not registered for scoring.',
        '* High-recoil nuclear uncertainties and the missing official LZ background/response information are unchanged. The likelihood remains `approximate_recast`.',
        '* CMS/Fermi/IceCube predictions cannot be inferred from a nucleon amplitude alone; no absent cross-channel prediction is treated as a passed constraint.',
        '* `local_pvalue=null`, `global_pvalue=null`. No statistical spin identification or new-particle discovery follows from this ranking.','',
        '## Files and executable entry points','',
        '* Scope and equations: `docs/SPIN_ONE_SPACE_20261017.md`; initial/follow-up goals: `docs/SPIN_ONE_GOALS_20261017.md`.',
        '* Main implementation: `src/dm_discovery/spin_one.py`, `vector_search.py`, and the standard spin-response extension in `complete_nuclear.py`.',
        '* `all_rounds.csv` records every cell; `current_comparison.csv` compares the current finalists; `amplitudes.json` contains exact candidate ASTs and fitted overall normalizations.',
        '* `finalist_functions.csv` lists every active finalist F coefficient, including independent p/n real and imaginary parts, with no omitted nonzero terms.',
        '* Reproduce the current bounded follow-up into a new output directory:',
        '```bash',
        '.venv/bin/python benchmarks/three_spin_followup_20261017.py --parent benchmarks/three_spin_v1_20261017 --output benchmarks/three_spin_next',
        '```','',
        'The next physics priority is validated matching and nuclear responses for the remaining vector tensor/velocity structures, '
        'followed by a prespecified broader search/calibration budget. Repeating a short DE run alone cannot establish completeness or spin sensitivity.','']
    (out/'REPORT.md').write_text('\n'.join(lines))
    write(out/'file_hashes.json',{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()})
    print(json.dumps(dict(counts=counts,best=[{k:r[k] for k in ('spin','branch','q','mass_GeV','delta_keV','delta_q')} for r in best]),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--first',type=Path,required=True);p.add_argument('--last',type=Path,required=True)
    a=p.parse_args();main(a.output,a.first,a.last)
