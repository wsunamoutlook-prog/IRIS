"""Audit, independent-start controls, and plots from immutable mass-profile runs."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'cache/mass_profile_matplotlib'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mass_profile_20261018 as scan
from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest
from dm_discovery.unified_schema import UnifiedCandidate,UnifiedConfig,FAMILIES
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger

Q_TOLERANCE=1e-4


def summaries():
    return [json.loads(p.read_text()) for p in sorted(scan.BASE.glob('s*/*/summary.json'))]


def q_decomposition(rows):
    """Read saved inner profiles; no extra likelihood evaluations or refitting."""
    raw=json.loads((ROOT/'benchmarks/lz_ec_rare_20261012/EC_q0p9/r1_constant_delta300/spec.json').read_text())
    counts=np.concatenate([s['counts'] for s in raw['samples']]).astype(float)
    labels=[(s['name'],i) for s in raw['samples'] for i in range(len(s['counts']))]
    high_index=labels.index(('science',888))
    with np.load(ROOT/'benchmarks/amplitude_campaign_20261011/moment_baseline.npz') as z:
        xe=z['x_edges'];ye=z['y_edges']
    output=[]
    for r in rows:
        if r['best'] is None:continue
        base=scan.BASE/r['spin']/scan.mass_key(r['mass_GeV']);fits=[]
        for p in (base/'work/profile').glob('*.json'):
            value=json.loads(p.read_text())
            if value['status']=='returned' and value['value']['converged']:fits.append(value['value'])
        null=next(f['evaluation'] for f in fits if f['fixed'].get('signal_strength')==0.)
        alt=next(f['evaluation'] for f in fits if f['evaluation']['parameters']==r['best']['fit']['parameters'])
        mu0=np.asarray(null['expected']);mu1=np.asarray(alt['expected']);qi=-2*(mu1-mu0)
        used=counts>0
        qi[used]+=2*counts[used]*np.log(mu1[used]/mu0[used])
        qa=2*(null['auxiliary_nll']-alt['auxiliary_nll'])
        assert abs(float(qi.sum())+qa-r['best']['q'])<1e-7
        top=[]
        for k in np.argsort(qi)[-12:][::-1]:
            name,i=labels[k];row=dict(sample=name,index=i,q=float(qi[k]),observed=int(counts[k]),null=float(mu0[k]),alternative=float(mu1[k]))
            if name in ('science','prompt','delayed'):
                a,b=np.unravel_index(i,(len(xe)-1,len(ye)-1))
                row.update(s1c_range=xe[a:a+2].tolist(),log10_s2c_range=ye[b:b+2].tolist())
            top.append(row)
        sample_q={s['name']:float(sum(q for q,(name,i) in zip(qi,labels) if name==s['name'])) for s in raw['samples']}
        output.append(dict(spin=r['spin'],mass_GeV=r['mass_GeV'],q=r['best']['q'],poisson_q=float(qi.sum()),auxiliary_q=qa,
            sample_q=sample_q,largest_positive_bin_contributions=top,
            fixed_high_s1_science_bin_888=dict(q=float(qi[high_index]),observed=int(counts[high_index]),null=float(mu0[high_index]),alternative=float(mu1[high_index])),
            note='Descriptive binwise decomposition after joint profiling; bins are not independent hypothesis tests.'))
    return output


def controls(anchors_only=False):
    if not anchors_only and len(summaries())!=len(scan.MASSES)*len(scan.SPINS):
        raise ValueError('Complete the declared grid before final independent controls')
    out=scan.BASE/'controls';out.mkdir(parents=True,exist_ok=True)
    cfg=UnifiedConfig(analysis_id='mass-profile-controls',complexity_weight=0,max_physics_calls=220,max_profile_calls=900,max_total_reserved_evaluations=4500000)
    ledger=WorkLedger(out,cfg);ev=UnifiedEvaluator(ROOT,cfg,ledger);rows=[]
    old=json.loads((ROOT/'benchmarks/assistant60_20261018/delivery/best_candidates.json').read_text())
    jobs=[('old_anchor',spin,old[spin]['best_q']['row']['best']) for spin in scan.SPINS]
    if not anchors_only:jobs += [('scan_best',s['spin'],s['best']) for s in summaries() if s['best']]
    for label,spin,previous in jobs:
        family=previous['family'];card=FAMILIES[family].model_validate(previous['card'])
        item=UnifiedCandidate(id='independent_start',family=family,amplitude_json=card.model_dump_json(),rationale='Independent null-start native evaluator check')
        result=ev.evaluate(item,card)
        row=dict(label=label,spin=spin,mass=card.mass_GeV,previous_q=previous['q'],result=result,
                 q_difference=result['q']-previous['q'] if result.get('q') is not None else None)
        row['passed']=result.get('status')=='scored' and abs(row['q_difference'])<=Q_TOLERANCE
        rows.append(row)
        print(json.dumps({k:v for k,v in row.items() if k!='result'}),flush=True)
    paired=[]
    if not anchors_only:
        all_rows=summaries()
        for mass in scan.MASSES:
            group=[r for r in all_rows if r['mass_GeV']==mass and r['best']]
            reference=max(group,key=lambda r:r['best']['q']);previous=reference['best']
            branch=next(b for b in scan.BRANCHES if reference['branches'][b]==previous)
            for spin in scan.SPINS:
                family,card=scan.make_card(spin,mass,branch,previous['x'])
                item=UnifiedCandidate(id='common_coordinates',family=family,amplitude_json=card.model_dump_json(),
                    rationale='Evaluate the same best-found coordinates in all three native spin families')
                result=ev.evaluate(item,card)
                paired.append(dict(mass=mass,spin=spin,source_spin=reference['spin'],branch=branch,x=previous['x'],result=result))
                print(json.dumps(dict(label='common_coordinates',mass=mass,spin=spin,q=result.get('q'))),flush=True)
    endpoint=[]
    if not anchors_only:
        for r in summaries():
            base=scan.BASE/r['spin']/scan.mass_key(r['mass_GeV'])
            for path in sorted(base.glob('*_*.json')):
                stage=json.loads(path.read_text())
                if 'failures' not in stage:continue
                for failure in stage['failures']:
                    if failure['reason']!='Outside fixed-mass scan coordinates':continue
                    raw=np.asarray(failure['x']);bb=np.asarray(scan.bounds(r['mass_GeV'],stage['branch']))
                    clipped=np.clip(raw,bb[:,0],bb[:,1]);error=float(np.max(abs(raw-clipped)/np.maximum(1,np.max(abs(bb),axis=1))))
                    if error>1e-10:raise ValueError('Not a roundoff-only endpoint violation')
                    family,card=scan.make_card(r['spin'],r['mass_GeV'],stage['branch'],clipped)
                    item=UnifiedCandidate(id='exact_endpoint',family=family,amplitude_json=card.model_dump_json(),
                        rationale='Independent control at exact declared bound; preserve original failed DE point')
                    result=ev.evaluate(item,card)
                    endpoint.append(dict(spin=r['spin'],mass=r['mass_GeV'],branch=stage['branch'],source=str(path.relative_to(ROOT)),
                        raw=raw.tolist(),clipped=clipped.tolist(),normalized_roundoff=error,result=result,
                        better_than_scan_best=result.get('q') is not None and result['q']>r['best']['q']+Q_TOLERANCE))
    spreads=[]
    for mass in scan.MASSES:
        group=[r for r in paired if r['mass']==mass]
        values=[r['result']['q'] for r in group if r['result'].get('q') is not None]
        if group:spreads.append(dict(mass=mass,all_scored=len(values)==3,q_spread=max(values)-min(values) if len(values)==3 else None))
    output=dict(rows=rows,common_coordinates=paired,spin_spreads=spreads,endpoint_controls=endpoint,counters=ledger.counters(),contract=ev.contract,
        q_tolerance=Q_TOLERANCE,all_passed=all(r['passed'] for r in rows),
        maximum_absolute_q_difference=max((abs(r['q_difference']) for r in rows if r['q_difference'] is not None),default=None))
    if not anchors_only:
        output['common_coordinate_checks_passed']=all(r['all_scored'] and r['q_spread']<=Q_TOLERANCE for r in spreads) and len(spreads)==len(scan.MASSES)
        output['all_passed']=output['all_passed'] and output['common_coordinate_checks_passed']
    immutable(out/('anchors.json' if anchors_only else 'summary.json'),output)


def report():
    rows=summaries();delivery=scan.BASE/'delivery';delivery.mkdir(parents=True,exist_ok=True)
    old=json.loads((ROOT/'benchmarks/assistant60_20261018/s0/contract.json').read_text())
    records=[];counts=dict(de=0,physics=0,profile=0);failures={};stages=[];nuisances=[];bound_hits=[];bound_distances=[]
    counters=dict(optimizer_evaluations=0,unresolved=0,real_api_calls=0,mock_calls=0,toys=0)
    contract_fingerprints=set()
    for r in rows:
        assert r['contract']['experiment']==old['experiment']
        assert r['contract']['fixed_mass_GeV']==r['mass_GeV']
        contract_fingerprints.add(tuple(r['contract'][k] for k in ('source_hash','driver_sha256','optimizer_sha256','protocol_sha256')))
        base=scan.BASE/r['spin']/scan.mass_key(r['mass_GeV'])
        cfg=UnifiedConfig.model_validate(r['contract']['config']);ledger=WorkLedger(base,cfg)
        assert ledger.counters()==r['counters']
        for k in counts:counts[k]+=r['counters']['reserved'][k]
        for k in counters:counters[k]+=r['counters'][k]
        for b in scan.BRANCHES:
            w=r['branches'][b]
            record=dict(spin=r['spin'],mass_GeV=r['mass_GeV'],branch=b,status='scored' if w else 'unresolved',q=w['q'] if w else None,
                delta_keV=w['card']['delta_keV'] if w else None,signal_count=w['selected_signal_count'] if w else None,
                fitted_G_GeV_minus2=w['card']['coefficient_GeV_minus2']*w['amplitude_scale'] if w else None,
                fitted_partial_wave=w['fitted_partial_wave'] if w else None,profile_limit_active=w['profile_limit_active'] if w else None,
                free_nucleon_matching_error=w['matching'].get('maximum_relative_error') if w else None,
                F_coordinates=json.dumps(w['x']) if w else None)
            records.append(record)
            if w:
                assert w['card']['mass_GeV']==r['mass_GeV'] and w['fit']['converged'] and w['fitted_partial_wave']<=.5*(1+1e-10)
                for name,value in w['fit']['parameters'].items():
                    nuisances.append(dict(spin=r['spin'],mass_GeV=r['mass_GeV'],branch=b,parameter=name,value=value))
                for i,(value,(lo,hi)) in enumerate(zip(w['x'],scan.bounds(r['mass_GeV'],b))):
                    bound_distances.append(dict(spin=r['spin'],mass_GeV=r['mass_GeV'],branch=b,
                        coordinate=i,value=value,bounds=[lo,hi],distance_to_lower=value-lo,
                        distance_to_upper=hi-value,fraction_of_range=min(value-lo,hi-value)/(hi-lo)))
                    if min(value-lo,hi-value)<=1e-5*(hi-lo):
                        bound_hits.append(dict(spin=r['spin'],mass_GeV=r['mass_GeV'],branch=b,coordinate=i,value=value,bounds=[lo,hi]))
        stages+=r['stages']
        for p in (base/'work/de').glob('*.json'):
            point=json.loads(p.read_text());value=point.get('value',{})
            if value.get('q') is None:
                reason=value.get('reason',point.get('reason','unresolved'));failures[reason]=failures.get(reason,0)+1
    byspin={s:sorted([r for r in rows if r['spin']==s],key=lambda r:r['mass_GeV']) for s in scan.SPINS}
    assert len(contract_fingerprints)==1
    controls_path=scan.BASE/'controls/summary.json'
    check=json.loads(controls_path.read_text()) if controls_path.exists() else None
    resume_path=scan.BASE/'verification/resume.json'
    resume=json.loads(resume_path.read_text()) if resume_path.exists() else None
    grid_replay_path=scan.BASE/'verification/full_grid_replay.json'
    grid_replay=json.loads(grid_replay_path.read_text()) if grid_replay_path.exists() else None
    transport_path=scan.BASE/'transport_pilot_20261018/summary.json'
    transport=json.loads(transport_path.read_text()) if transport_path.exists() else None
    interrupted_path=scan.BASE/'interrupted_attempts_20261018/manifest.json'
    interrupted=None
    if interrupted_path.exists():
        original=json.loads(interrupted_path.read_text())
        interrupted=dict(cells=len(original['cells']),reserved={k:0 for k in counts},unresolved=0,
            method='Original interrupted files preserved; four bounded fresh runs with identical inputs/seeds. No unknown work result is fabricated.')
        for item in original['cells']:
            for name,sha in item['file_sha256'].items():
                assert scan.hashlib.sha256((ROOT/item['archive_path']/name).read_bytes()).hexdigest()==sha
            for k in counts:interrupted['reserved'][k]+=item['counters']['reserved'][k]
            interrupted['unresolved']+=item['counters']['unresolved']
        interrupted['fresh_replays_completed']=(interrupted_path.parent/'replay_summary.json').exists()
    summary=dict(completed_cells=len(rows),expected_cells=len(scan.MASSES)*3,counts=counts,counters=counters,failures=failures,bound_hits=bound_hits,bound_distances=bound_distances,
        scored_DE=sum(s['scored'] for s in stages),DE_converged_stages=sum(s['DE_converged'] for s in stages),total_stages=len(stages),
        dataset_hash=old['experiment']['dataset_hash'],background_hash=old['experiment']['background_hash'],inference_tier='approximate_recast',global_pvalue=None,
        source_hash=rows[0]['contract']['source_hash'],evaluator_version=rows[0]['contract']['evaluator_version'],
        independent_controls={k:check[k] for k in ('q_tolerance','all_passed','maximum_absolute_q_difference')} if check else None,
        resume_check=resume,interrupted_work_separate=interrupted,
        full_grid_replay_check=None if grid_replay is None else {k:v for k,v in grid_replay.items() if k!='records'},
        neighbor_transport_controls=None if transport is None else dict(
            counters=transport['counters'],
            rows=[dict(source_mass_GeV=r['source_mass_GeV'],target_mass_GeV=r['target_mass_GeV'],
                       delta_keV=r['x'][0],q=r['result'].get('q'),status=r['result']['status']) for r in transport['rows']]),
        best={s:max((r['best'] for r in rr if r['best']),key=lambda w:w['q'],default=None) for s,rr in byspin.items()})
    summary['status']=('scan_in_progress' if len(rows)<len(scan.MASSES)*3 else
                       'scan_complete_controls_pending' if check is None else
                       'completed_with_passed_controls' if check['all_passed'] else 'controls_need_investigation')
    summary['branch_winner_checks']=dict(
        largest_free_nucleon_matching_error=max((r['free_nucleon_matching_error'] for r in records if r['free_nucleon_matching_error'] is not None),default=None),
        largest_fitted_partial_wave=max((r['fitted_partial_wave'] for r in records if r['fitted_partial_wave'] is not None),default=None),
        profile_limit_active_count=sum(bool(r['profile_limit_active']) for r in records))
    if check:
        summary['independent_controls'].update(
            native_q_comparisons=len(check['rows']),
            common_coordinate_comparisons=len(check['common_coordinates']),
            maximum_common_coordinate_spin_spread=max(r['q_spread'] for r in check['spin_spreads'] if r['q_spread'] is not None),
            endpoint_comparisons=len(check['endpoint_controls']),
            endpoint_unscored=sum(r['result'].get('q') is None for r in check['endpoint_controls']),
            endpoints_better_than_scan_best=sum(r['better_than_scan_best'] for r in check['endpoint_controls']),
            separate_work_counters=check['counters'])
    summary['mass_comparison']={}
    for spin,rr in byspin.items():
        good=[r for r in rr if r['best']]
        best=max(good,key=lambda r:r['best']['q'])
        high=[r['best']['q'] for r in good if r['mass_GeV']>=500]
        summary['mass_comparison'][spin]=dict(
            best_evaluated_mass_GeV=best['mass_GeV'],q=best['best']['q'],
            sampled_500_to_5000_GeV_q_spread=max(high)-min(high),
            interpretation='Finite conditional family: broad high-mass plateau, not a calibrated interval or a global optimum.')
    (delivery/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    with (delivery/'mass_profiles.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n');writer.writeheader();writer.writerows(records)
    with (delivery/'profiled_parameters.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(nuisances[0]),lineterminator='\n');writer.writeheader();writer.writerows(nuisances)
    decomposition=q_decomposition(rows)
    (delivery/'q_decomposition.json').write_text(json.dumps(decomposition,indent=2)+'\n')
    common=[] if check is None else check.get('common_coordinates',[])
    if common:
        common_records=[]
        for r in common:
            w=r['result']
            common_records.append(dict(spin=r['spin'],mass_GeV=r['mass'],source_spin=r['source_spin'],branch=r['branch'],
                q=w.get('q'),delta_keV=w['card']['delta_keV'],signal_count=w.get('selected_signal_count'),
                G_GeV_minus2=w['card']['coefficient_GeV_minus2']*w['amplitude_scale'] if w.get('q') is not None else None,
                F_coordinates=json.dumps(r['x'])))
        with (delivery/'common_coordinates.csv').open('w') as f:
            writer=csv.DictWriter(f,fieldnames=list(common_records[0]),lineterminator='\n');writer.writeheader();writer.writerows(common_records)
        valid_common=[r for r in common_records if r['spin']=='s0' and r['q'] is not None]
        if valid_common:
            peak=max(valid_common,key=lambda r:r['q'])
            contrasts=[dict(**r,q_loss_from_best_evaluated=peak['q']-r['q']) for r in valid_common]
            (delivery/'mass_contrasts.json').write_text(json.dumps(dict(
                reference_mass_GeV=peak['mass_GeV'],reference_q=peak['q'],rows=contrasts,
                note='Native evaluations of shared coordinates in scalar family; each spin independently checked. Descriptive finite-search contrasts, not calibrated mass intervals.'),indent=2)+'\n')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,3,figsize=(12.4,7.2),sharex='col',sharey='row')
    colors={'elastic':'#8c9aa5','endothermic':'#126b95','exothermic':'#c36e28'}
    for col,(spin,rr) in enumerate(byspin.items()):
        for branch in scan.BRANCHES:
            good=[r for r in rr if r['branches'][branch]]
            axes[0,col].plot([r['mass_GeV'] for r in good],[r['branches'][branch]['q'] for r in good],'.-',label=branch,color=colors[branch])
        good=[r for r in rr if r['best']];m=[r['mass_GeV'] for r in good]
        axes[0,col].plot(m,[r['best']['q'] for r in good],'ko',ms=3,label='best evaluated')
        branches=[next(b for b in scan.BRANCHES if r['branches'][b]==r['best']) for r in good]
        dd=[r['best']['card']['delta_keV'] for r in good]
        axes[1,col].scatter(m,dd,c=[colors[b] for b in branches],s=20,zorder=3)
        for j in range(1,len(good)):
            if branches[j]==branches[j-1]:axes[1,col].plot(m[j-1:j+1],dd[j-1:j+1],color=colors[branches[j]],lw=1)
        shared=sorted([r for r in common if r['spin']==spin and r['result'].get('q') is not None],key=lambda r:r['mass'])
        if shared:
            axes[0,col].plot([r['mass'] for r in shared],[r['result']['q'] for r in shared],'k--',lw=1.2,label='shared-candidate check')
            axes[1,col].plot([r['mass'] for r in shared],[r['result']['card']['delta_keV'] for r in shared],'kx',ms=4)
        axes[0,col].set_title('Spin '+{'s0':'0','s05':'1/2','s1':'1'}[spin])
        for ax in axes[:,col]:
            ax.set_xscale('log');ax.grid(alpha=.2);ax.axvline(500,color='gray',ls=':',lw=1)
            ax.set_xlim(45,5600)
        axes[1,col].set_xticks([50,100,300,1000,3000],['50','100','300','1000','3000'])
        axes[1,col].set_xlabel('Fixed incoming mass [GeV]')
        axes[0,col].legend(fontsize=8)
    axes[0,0].set_ylabel(r'$q=2(\mathrm{NLL}_{0}-\mathrm{NLL}_{\mathrm{fit}})$')
    axes[1,0].set_ylabel(r'Best evaluated $\delta$ [keV]')
    title='Frozen LZ approximate recast: conditional P / SP / I×P mass profiles'
    if len(rows)<len(scan.MASSES)*3:title+=f' — in progress ({len(rows)}/36)'
    fig.suptitle(title)
    fig.text(.5,.01,'Finite DE: all branches coarse; best coarse branch refined. No calibrated intervals or significance. Dotted: old mass floor.',ha='center',fontsize=8.5)
    fig.tight_layout(rect=(0,.035,1,.95));fig.savefig(delivery/'mass_profiles.png',dpi=180);fig.savefig(delivery/'mass_profiles.pdf');plt.close(fig)
    text=['# Fixed-mass scan of the three winning amplitude families','',
          f'Status: **{summary["status"]}**.','',
          'Frozen LZ approximate_recast; global_pvalue=null. This is a finite optimization in P/SP/I*P with linear t dressing, not a profile over all theories.','',
          f'The best evaluated grid mass in the scalar family is {summary["mass_comparison"]["s0"]["best_evaluated_mass_GeV"]:g} GeV. Across the sampled 500–5000 GeV masses, its best-found q changes by only {summary["mass_comparison"]["s0"]["sampled_500_to_5000_GeV_q_spread"]:.6f}. The result supports a broad conditional mass/splitting degeneracy, rather than a sharply measured TeV mass. The other spins and native checks are detailed below. This does not establish a continuous optimum or exclude masses outside the finite search domain.','',
          f'Completed {len(rows)}/36 mass/spin cells, three branches each. Counts: {counts}. Scored DE points: {summary["scored_DE"]}.',
          f'Optimizer/objective and execution counters: {counters}. Independent numerical controls are counted separately.',
          f'DE termination convergence: {summary["DE_converged_stages"]}/{len(stages)} stages. A converged background fit does not imply converged DE.',
          '', '| Spin | Mass (GeV) | Elastic q | Endothermic q | Exothermic q | Best delta (keV) |', '|---|---:|---:|---:|---:|---:|']
    for spin,rr in byspin.items():
        for r in rr:
            q=[f'{r["branches"][b]["q"]:.6f}' if r['branches'][b] else 'unscored' for b in scan.BRANCHES]
            delta=f'{r["best"]["card"]["delta_keV"]:.6f}' if r['best'] else 'unscored'
            text.append(f'| {spin} | {r["mass_GeV"]:.4f} | '+ ' | '.join(q)+f' | {delta} |')
    if common:
        text+=['','## Common-coordinate native checks','',
            'For each mass, take the best coordinates found by any of the three independent DE runs and evaluate those same coordinates in each native spin family. Each score comes from its own spin-family evaluation; it is never transferred from another spin. The ledger reuses an identical card if that native evaluation was already completed, so these comparisons need not create additional physics calls. Work counts distinguish comparisons from new evaluations. The original independent DE results above remain unchanged.',
            '', '| Mass (GeV) | q, spin 0 | q, spin 1/2 | q, spin 1 | Branch | delta (keV) |', '|---|---:|---:|---:|---|---:|']
        for mass in scan.MASSES:
            group=[next(r for r in common if r['mass']==mass and r['spin']==spin) for spin in scan.SPINS]
            qq=[f'{r["result"]["q"]:.8f}' if r['result'].get('q') is not None else 'unscored' for r in group]
            text.append(f'| {mass:.4f} | '+' | '.join(qq)+f' | {group[0]["branch"]} | {group[0]["result"]["card"]["delta_keV"]:.6f} |')
        text+=['','This shared-candidate envelope is a lower bound on the best possible fit in the declared domain, not a proof of the exact profile likelihood. It controls a finite-DE source of apparent spin dependence.']
        if valid_common:
            high=[r['q'] for r in valid_common if r['mass_GeV']>=500]
            high_text=(f'q ranges from {min(high):.8f} to {max(high):.8f} (spread {max(high)-min(high):.8f})' if high else 'native scores remain unresolved')
            text+=['','### Descriptive mass contrast','',
                f'Among these evaluated shared candidates, the largest native q is {peak["q"]:.8f} at {peak["mass_GeV"]:.6g} GeV. For the sampled masses at or above 500 GeV, {high_text}. This is not a confidence interval or a claim that the continuous mass optimum has been located.',
                '', '| Mass (GeV) | Native q | Loss relative to the best evaluated q | delta (keV) |', '|---|---:|---:|---:|']
            for r in contrasts:
                text.append(f'| {r["mass_GeV"]:.4f} | {r["q"]:.8f} | {r["q_loss_from_best_evaluated"]:.8f} | {r["delta_keV"]:.6f} |')
    text+=['','## Best evaluated amplitudes','',
           'Scalar: M_N = F_N (m_a+m_b) ubar_N i gamma5 u_N. Fermion: M_N = F_N (ubar_b u_a)(ubar_N i gamma5 u_N). Vector: M_N = F_N (-epsilon_out* dot epsilon_in)(m_a+m_b) ubar_N i gamma5 u_N. These are the historical winning covariants, not the entire 4/16/36-dimensional spin alphabets.',
           '', '| Spin | Mass | delta | G [GeV^-2] | b_p | a_n | b_n | c_n | fitted signal count |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for spin,w in summary['best'].items():
        if not w:continue
        xx=w['x'];v=list(xx)+[0.] if len(xx)==3 else xx[1:]
        text.append(f'| {spin} | {w["card"]["mass_GeV"]:.6g} | {w["card"]["delta_keV"]:.6g} | {w["card"]["coefficient_GeV_minus2"]*w["amplitude_scale"]:.8g} | '+' | '.join(f'{a:.8g}' for a in v)+f' | {w["selected_signal_count"]:.8g} |')
    text+=['','## Which observations improve the likelihood?', '',
        'The objective includes the entire frozen science and control samples plus their auxiliary constraints. q_decomposition.json reconstructs q from the saved expected counts and auxiliary NLLs, with agreement better than 1e-7. Binwise contributions are descriptive; they are not separate significance tests. The fixed high-S1 science bin 888 has S1c in [500,550] and log10(S2c) in [3.95,3.975].',
        '', '| Scalar mass (GeV) | Total q | q contribution of high-S1 bin | Expected events in that bin | Largest positive bin: S1c range |', '|---|---:|---:|---:|---|']
    for r in sorted((x for x in decomposition if x['spin']=='s0'),key=lambda r:r['mass_GeV']):
        h=r['fixed_high_s1_science_bin_888'];top=r['largest_positive_bin_contributions'][0]
        text.append(f'| {r["mass_GeV"]:.4f} | {r["q"]:.6f} | {h["q"]:.6f} | {h["alternative"]:.8g} | {top.get("s1c_range",top["sample"])} |')
    text+=['','A low-mass fit can improve lower-S1 observations while leaving the high-S1 event unexplained. Do not automatically attribute every positive total q to the original anomaly. The bin decomposition includes background re-profiling and is not a decomposition into separately fitted particle hypotheses.']
    text+=['','## Optimization diagnostics','',
           'Coarse DE: 8 members × up to 4 evaluations per member. Refinement of the best coarse branch: 12 members × up to 8. The best point includes coarse and refined evaluations. Background and signal normalization are profiled for each physical point; failed/numerically unresolved points have no q.',
           '', 'F/G: proton 1+b_p x; neutron a_n+b_n x+i c_n, x=-t/(0.25 GeV)^2. Elastic c_n=0. Bounds and exclusions are in the predeclared goals file. Generic population fraction is conditional, especially for exothermic heavy incoming states.',
           '', f'Native independent-control summary: `{summary["independent_controls"]}`. The predeclared tolerance is |delta q| <= 1e-4. See controls/summary.json for original/native q values, all fits, and separate work counts.',
           '', f'Completed-cell replay check: `{resume}`.',
           '', f'Completed-grid replay check: `{summary["full_grid_replay_check"]}`.',
           '', f'Interrupted local work, counted separately from the completed scan: `{interrupted}`. The original four incomplete ledgers are retained byte-for-byte with a checksum manifest. Their outstanding reservations remain unknown; fresh deterministic reruns use new ledgers rather than replacing unknown results. The completed-cell replay test above is not a claim of arbitrary mid-call recovery.',
           '', 'Before the scan: full repository validation 1053 passed (logs/mass_profile_validation_20261018.log). Targeted recheck: 20 passed (logs/mass_profile_targeted_recheck_20261018.log). These are software/physics regression tests, not independent experimental validation.',
           '', 'All branch-winner nuisance values are in delivery/profiled_parameters.csv; all F coordinates and fitted normalizations are in delivery/mass_profiles.csv. Bound hits (within 1e-5 of coordinate range) are recorded in delivery/summary.json. A nuisance profile converging does not prove that DE located the global optimum.',
           'The same summary also lists the actual distances of every optimized coordinate to both bounds. A point can be scientifically sensitive to the finite domain without meeting the strict numerical bound-hit threshold. In particular, the exothermic range ends at -400 keV; this run cannot exclude stronger splittings or lower masses outside its stated domain.',
           'The 200 GeV winner has delta approximately -399.897 keV, close to that boundary; the 100 GeV winner is approximately -394.200 keV. Their lower q does not exclude models with a broader splitting range. The 50 GeV winner mainly fits lower-S1 observations and does not improve the original high-S1 bin.',
           '', '## Why a mass/splitting degeneracy is possible', '',
           r'At fixed nuclear recoil E, v_min = |m_T E / mu_chiT + delta| / sqrt(2 m_T E), and m_T/mu_chiT = 1 + m_T/m_chi. On the same sign branch, delta(m) = delta(m0) + m_T E (1/m0 - 1/m) preserves v_min at that E. This identity is a starting guess, not equality of entire recoil spectra. The F coefficients and profiled normalization can partly compensate remaining spectral/rate changes. At large mass the reduced mass saturates, further weakening mass information.',
           '', f'Two additional native scalar evaluations transport the 500 GeV winner to 400 and 300 GeV at the illustrative E=248 keV with m_T=122 GeV, holding the F shape fixed and re-profiling background and normalization: `{summary["neighbor_transport_controls"]}`. These are independently counted controls, not extra DE results or a claim of full-spectrum equivalence. They do not replace the immutable mass scans. The algebraic identity check is recorded in verification/kinematic_identity.json.',
           '', 'These curves are conditional on the frozen halo, incoming population, leading nuclear responses, detector response, and background constraints. They neither measure a Higgsino relic mass nor certify a UV particle identity. A thermal-relic prior was not imposed. Low-mass exothermic solutions require an available heavy incoming population, which is assumed here rather than cosmologically predicted.',
           '', 'The matching checks compare the exact free-nucleon amplitude to its implemented NR truncation. They are not accuracy bounds on xenon nuclear many-body response or high-energy detector response. The unitarity checks impose the existing finite-energy partial-wave ceiling, not a full S-matrix or UV-completion certificate.',
           f'Aggregate checks over all branch winners: `{summary["branch_winner_checks"]}`.',
           '', '## Failures', '', '```json',json.dumps(failures,indent=2),'```','',
           '## Provenance','',f'Dataset: `{summary["dataset_hash"]}`',f'Background: `{summary["background_hash"]}`',
           f'Evaluator: `{summary["evaluator_version"]}`; core source hash: `{summary["source_hash"]}`.',
           'Event, kernel, nuclear and auxiliary hashes exactly match the previous 60-round campaign. Domain-only evaluator update 0.20.1; fresh journals; no historical score edits.',
           '', 'Reproducible command: `.venv/bin/python benchmarks/mass_profile_20261018.py --workers 2` (completed cells are integrity-checked and reused).',
           'Independent control command: `.venv/bin/python benchmarks/mass_profile_report_20261018.py --controls`.',
           'Report command: `.venv/bin/python benchmarks/mass_profile_report_20261018.py`.']
    (ROOT/'docs/MASS_PROFILE_REPORT_20261018.md').write_text('\n'.join(text)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('best','failures','bound_distances')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--controls',action='store_true');p.add_argument('--anchors',action='store_true');a=p.parse_args()
    if a.controls or a.anchors:controls(a.anchors)
    else:report()
