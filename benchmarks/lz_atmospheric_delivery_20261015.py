"""Collect the audit evidence, including failures; do not change fit results."""
from pathlib import Path
import json,shutil
from lz_atmospheric_comparison_20261015 import ROOT,write,sha

def main():
    out=ROOT/'benchmarks/atmospheric_delivery_20261015';out.mkdir(exist_ok=False)
    preservation=json.loads((ROOT/'logs/atmospheric_before_20261015/preservation.json').read_text())
    changes=[p for p,h in preservation.items() if sha(ROOT/p)!=h]
    if changes!=['src/dm_discovery/__init__.py']:
        raise ValueError('Unintended historical change: '+repr(changes))
    write(out/'preservation.json',dict(archived_files=len(preservation),changed=changes,
        reason='Evaluator version only; all old theory, detector and signal/data artifacts preserved'))
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    shutil.copy2(ROOT/'logs/validation_summary.json',out/'validation_summary.json')
    for name in ('before_validation','new_validation'):
        shutil.copy2(Path('/tmp')/f'dm_atmo_{name}_20261015.log',out/f'{name}.log')
    final=ROOT/'benchmarks/atmospheric_comparison_final_20261015'
    contract=json.loads((final/'contract.json').read_text())
    attempts=[]
    for name in ('atmospheric_comparison_20261015','atmospheric_comparison_v2_20261015',
                 'atmospheric_forced_20261015','atmospheric_comparison_final_20261015'):
        for row in json.loads((ROOT/'benchmarks'/name/'attempts.json').read_text()):
            attempts.append(dict(run=name,**row))
    if len(attempts)>80:raise ValueError('Budget exceeded')
    checks=json.loads((ROOT/'benchmarks/atmospheric_review_final_20261015/checks.json').read_text())
    impact=json.loads((ROOT/'benchmarks/atmospheric_tail_impact_20261015/tail_impact.json').read_text())
    write(out/'attempt_inventory.json',attempts)
    summary=dict(status='conditional_fit_complete_with_explicit_template_precision_exception',
        **{k:contract[k] for k in ('source_hash','dataset_hash','event_hash','evaluator_version','inference_tier','local_pvalue','global_pvalue')},
        tests_passed=validation['passed'],tests_failed=validation['failed'],
        profile_starts=len(attempts),converged_attempts=sum(r['converged'] for r in attempts),
        optimizer_objective_calls=sum(r['optimizer_evaluations'] for r in attempts),
        unique_paired_comparisons=12,forced_yield_profiles=6,real_API_calls=0,toys=0,
        strict_template_checks_failed=[r for r in checks if not r['passed']],
        maximum_nll_interpolation_error_audited=impact['maximum_nll_error'],
        missing=['SURF/run-specific verified flux and covariance','official selected NR response and atmospheric PDFs',
                 'full weak nuclear response, inelastic and secondary channels'],
        old_physics_changed=False,default_search_background_replaced=False)
    write(out/'summary.json',summary)
    paths=[ROOT/'docs/ATMOSPHERIC_NEUTRINO_GOALS_20261015.md',ROOT/'docs/ATMOSPHERIC_NEUTRINO_REPORT_20261015.md']
    paths+=list((ROOT/'benchmarks').glob('lz_atmospheric_*20261015.py'))
    paths+=list((ROOT/'benchmarks/atmospheric_comparison_final_20261015').glob('*.json'))
    paths+=[final/'comparison.csv',ROOT/'benchmarks/atmospheric_bank_v3_20261015/manifest.json',
        ROOT/'benchmarks/atmospheric_review_final_20261015/checks.json',
        ROOT/'benchmarks/atmospheric_tail_impact_20261015/tail_impact.json']
    write(out/'files_sha256.json',{str(p.relative_to(ROOT)):sha(p) for p in paths})
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
