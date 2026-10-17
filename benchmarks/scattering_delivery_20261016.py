"""Collect actual artifacts; never edit rankings or historical attempts."""
import argparse,csv,json,shutil
from pathlib import Path
from collections import Counter
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.f_grammar import Expression
ROOT=Path(__file__).resolve().parents[1]


def csvfile(path,rows):
    if rows:
        with path.open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def amplitude_note(path,rows):
    def polynomial(real,imag):
        rr=Expression.model_validate(json.loads(real)).polynomial()
        ii=Expression.model_validate(json.loads(imag)).polynomial() if imag and imag!='null' else {}
        pieces=[]
        for power in sorted(set(rr)|set(ii)):
            value=complex(rr.get(power,0),ii.get(power,0))
            if not value:continue
            number=f'{value.real:.7g}' if not value.imag else f'({value.real:.7g}{value.imag:+.7g}i)'
            monomial=(' x'+(f'^{power[0]}' if power[0]!=1 else '') if power[0] else '')+(' y'+(f'^{power[1]}' if power[1]!=1 else '') if power[1] else '')
            pieces.append(number+monomial)
        return ' + '.join(pieces) if pieces else '0'
    lines=['# Final retained amplitudes','',
        'M_N = C sum_b h_b^N A_b. x=-t/(0.25 GeV)^2. C has dimension GeV^-2. Listed numbers are rounded display values; candidate JSON files are authoritative.',
        'Scalar labels use the regular coordinates in SCALAR_THEORY_SPACE_20261016.md; integer fermion directions are zero-based row-major X_i N_j. They are not NR operator numbers.',
        'The same candidate shape is shown separately for GCN/JJ55 because its fitted common normalization can differ. This is not a list of independent particles.','']
    last=None
    for r in rows:
        key=(r['mode'],r['key'])
        if key!=last:
            lines+=['## '+r['mode']+' / '+r['key'],'',f"C = {r['common_physical_coefficient_GeV_minus2']:.10g} GeV^-2",'',
                '| Block | h_p | h_n |','|---|---|---|'];last=key
        label=str(r['direction']) if r['direction'] is not None else '`'+r['contact']+'`'
        lines.append('| '+label+' | '+polynomial(r['proton'],r['proton_imag'])+' | '+polynomial(r['neutron'],r['neutron_imag'])+' |')
    path.write_text('\n'.join(lines)+'\n')


def main(out):
    out.mkdir(parents=True,exist_ok=False);fits=[];ledger=[];hashes={};amplitudes=[];nuisances=[]
    for mode in ('legacy','extended'):
        for stage in ('v1','refine_v1','recheck_v1'):
            disk_stage=('resume_v2' if mode=='legacy' else 'v1') if stage=='v1' else ('refine_v2' if mode=='extended' and stage=='refine_v1' else ('recheck_v2' if mode=='extended' and stage=='recheck_v1' else stage))
            p=ROOT/f'benchmarks/scattering_{mode}_{disk_stage}_20261016'
            summary=json.loads((p/'summary.json').read_text());rows=json.loads((p/'results.json').read_text())
            if stage=='recheck_v1' and summary['status']!='passed':raise ValueError('Unresolved final recheck: '+str(p))
            hashes[str(p/'summary.json')]=sha(p/'summary.json');hashes[str(p/'results.json')]=sha(p/'results.json')
            inputs=[p]+[Path(x) for x in summary.get('interrupted_directories',[])]
            trials=[json.loads(l) for pp in inputs for f in pp.glob('*/trials.jsonl') for l in f.read_text().splitlines()]
            profiles=[json.loads(l) for pp in inputs for l in (pp/'profiles.jsonl').read_text().splitlines()]
            ledger.append(dict(mode=mode,stage=stage,source_hash=summary['source_hash'],DE_objective_calls=summary.get('DE_calls',0),
                actual_trial_records=len(trials),scored_screens=sum(x['q'] is not None for x in trials),
                nuisance_profile_starts=sum(len((pp/'profile_reservations.jsonl').read_text().splitlines()) for pp in inputs),completed_profiles=len(profiles),nuisance_objective_evaluations=sum(x['calls'] for x in profiles),
                failed_profile_starts=sum(not x['converged'] for x in profiles),full_audits=summary['full_audits'],real_API_calls=0,toys=0))
            for item in rows:
                b=item['recheck'] if stage=='recheck_v1' else item['best']
                if not b or b['status']!='scored':continue
                c=b['candidate'];key=item.get('key',f"spin{item['spin']}_{item['branch']}_{item['nuclear']}") if stage=='recheck_v1' else item['key']
                fits.append(dict(mode=mode,stage=stage,key=key,spin=item['spin'],branch=item['branch'],
                    nuclear=item.get('nuclear',mode),q=item.get('best_q',b['q']),mass_GeV=c['mass_GeV'],delta_keV=c['delta_keV'],
                    selected_count=b['selected_signal_count'],physical_coefficient_GeV_minus2=b['coefficient_GeV_minus2'],
                    fitted_partial_wave=b['fitted_partial_wave'],fold_error=b['fold_error'],profile_q_spread=item.get('q_spread'),
                    recheck_status=item.get('status'),DE_converged=item.get('DE_converged'),source_hash=b['source_hash'],
                    dataset_hash=b['dataset_hash'],event_hash=b['event_hash'],background_hash=b['background_hash'],
                    inference_tier=b['inference_tier'],global_pvalue=None))
                if stage=='recheck_v1':
                    null=json.loads((p/'null.json').read_text())['evaluation']['parameters']
                    for name,value in b['fit']['evaluation']['parameters'].items():
                        if name!='signal_strength':nuisances.append(dict(mode=mode,key=key,parameter=name,null_value=null[name],fitted_value=value,shift=value-null[name]))
                    for j,term in enumerate(c.get('terms',c.get('blocks',[]))):
                        amplitudes.append(dict(mode=mode,key=key,spin=item['spin'],term=j,direction=term['direction'],
                            contact=json.dumps(term.get('contact')),reference_GeV=c['reference_GeV'],
                            common_physical_coefficient_GeV_minus2=b['coefficient_GeV_minus2'],
                            proton=json.dumps(term['proton']),neutron=json.dumps(term['neutron']),
                            proton_imag=json.dumps(term.get('proton_imag')),neutron_imag=json.dumps(term.get('neutron_imag'))))
    for suffix in ('v1','refined_v1'):
        controls=ROOT/f'benchmarks/scattering_controls_{suffix}_20261016'
        cs=json.loads((controls/'summary.json').read_text());cp=[json.loads(l) for l in (controls/'profiles.jsonl').read_text().splitlines()]
        ledger.append(dict(mode='three_bank_controls',stage=suffix,source_hash=cs['source_hash'],DE_objective_calls=0,actual_trial_records=0,scored_screens=0,
            nuisance_profile_starts=len((controls/'profile_reservations.jsonl').read_text().splitlines()),completed_profiles=len(cp),nuisance_objective_evaluations=sum(x['calls'] for x in cp),failed_profile_starts=sum(not x['converged'] for x in cp),full_audits=cs['full_audits'],real_API_calls=0,toys=0))
        for item in json.loads((controls/'results.json').read_text()):
            b=item['result']
            if b['status']!='scored':continue
            c=b['candidate']
            fits.append(dict(mode='legacy' if item['nuclear']=='legacy' else 'extended',stage='historical_control' if suffix=='v1' else 'historical_control_refined',key='A14',spin=.5,branch='endothermic',
                nuclear=item['nuclear'],q=b['q'],mass_GeV=c['mass_GeV'],delta_keV=c['delta_keV'],selected_count=b['selected_signal_count'],
                physical_coefficient_GeV_minus2=b['coefficient_GeV_minus2'],fitted_partial_wave=b['fitted_partial_wave'],fold_error=b['fold_error'],profile_q_spread=None,
                recheck_status=None,DE_converged=None,source_hash=b['source_hash'],dataset_hash=b['dataset_hash'],event_hash=b['event_hash'],background_hash=b['background_hash'],
                inference_tier=b['inference_tier'],global_pvalue=None))
        hashes[str(controls/'results.json')]=sha(controls/'results.json')
    # Charge the interrupted refinement, including its one unfinished reservation.
    for stage in ('refine_v1','recheck_v1'):
        p=ROOT/f'benchmarks/scattering_extended_{stage}_20261016'
        trials=[json.loads(l) for f in p.glob('*/trials.jsonl') for l in f.read_text().splitlines()]
        profiles=[json.loads(l) for l in (p/'profiles.jsonl').read_text().splitlines()]
        reserved=sum(len(f.read_text().splitlines()) for f in p.glob('*/reservations.jsonl'))
        ledger.append(dict(mode='extended',stage='unfinished_'+stage,source_hash=json.loads((p/'contract.json').read_text())['source_hash'],DE_objective_calls=reserved,
            actual_trial_records=len(trials),scored_screens=sum(x.get('q') is not None for x in trials),nuisance_profile_starts=len((p/'profile_reservations.jsonl').read_text().splitlines()),completed_profiles=len(profiles),
            nuisance_objective_evaluations=sum(x['calls'] for x in profiles),failed_profile_starts=sum(not x['converged'] for x in profiles),
            full_audits=len(list(p.glob('*/result.json'))),real_API_calls=0,toys=0))
    csvfile(out/'fit_comparison.csv',fits);csvfile(out/'run_counts.csv',ledger);csvfile(out/'amplitudes.csv',amplitudes);csvfile(out/'background_parameter_shifts.csv',nuisances)
    amplitude_note(out/'final_amplitudes.md',amplitudes)
    for field in ('dataset_hash','event_hash','background_hash'):
        if len({f[field] for f in fits})!=1:raise ValueError('Frozen input mismatch: '+field)
    de=sum(x['DE_objective_calls'] for x in ledger)
    if de>1500:raise ValueError('Combined objective budget exceeded')
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text());source=source_fingerprint(ROOT)
    if validation['status']!='passed' or validation['source_hash']!=source:raise ValueError('Current source validation missing')
    shutil.copy2(ROOT/'logs/validation_summary.json',out/'validation.json')
    for name in ('capability_matrix.csv','source_changes.json'):shutil.copy2(ROOT/'benchmarks/elastic_inelastic_capabilities_20261016'/name,out/name)
    diagnostics={}
    for name in ('scattering_response_points_v1_20261016','scattering_response_points_refined_v1_20261016','scattering_response_finalists_v1_20261016','scattering_legacy_response_points_v1_20261016'):
        p=ROOT/'benchmarks'/name/'summary.json';diagnostics[name]=json.loads(p.read_text());hashes[str(p)]=sha(p)
        if name in ('scattering_response_finalists_v1_20261016','scattering_legacy_response_points_v1_20261016') and diagnostics[name]['status']!='passed':raise ValueError('Unresolved finalist response')
    write(out/'interpolation_checks.json',diagnostics)
    write(out/'artifact_hashes.json',hashes)
    reference=[json.loads((ROOT/'benchmarks'/p/'manifest.json').read_text()) for p in
        ('complete_nuclear_gcn_v3_20261016','complete_nuclear_jj55_v1_20261016','complete_scalar_reference_gcn_v1_20261016','complete_scalar_reference_jj55_v1_20261016')]
    write(out/'summary.json',dict(status='collected',source_hash=source,evaluator_version=EVALUATOR_VERSION,
        inference_tier='approximate_recast',dataset_hash=fits[0]['dataset_hash'],event_hash=fits[0]['event_hash'],background_hash=fits[0]['background_hash'],
        DE_objective_calls=de,nuisance_profile_starts=sum(x['nuisance_profile_starts'] for x in ledger),
        full_audits=sum(x['full_audits'] for x in ledger),real_API_calls=0,toys=0,global_pvalue=None,
        validated_rate_ratio_comparisons=sum(x['reference_comparisons'] for x in reference),validated_reference_process_calls=sum(x['reference_calls'] for x in reference),
        output_files_at_collection=sum(1 for p in out.rglob('*') if p.is_file())+1,complete_nuclear_theory_space=False,
        independent_structures=None,notes='No independent-structure count or global optimum claimed; profile starts include interrupted reservations, profile objective evaluations include only completed logged attempts; output-file count covers this delivery directory only'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();main(a.output)
