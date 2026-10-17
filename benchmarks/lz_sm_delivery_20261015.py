"""Audit immutable fit outputs and write a reproducibility manifest, no fitting."""
from pathlib import Path
import argparse,csv,json
from lz_sm_comparison_20261015 import ROOT,write,preserved,sha,source_fingerprint
from dm_discovery import EVALUATOR_VERSION

def main(out):
    out.mkdir(parents=True,exist_ok=False);preserved()
    b=ROOT/'benchmarks';main=b/'sm_comparison_v1_20261015';total=b/'sm_total_tag_20261015'
    led=json.loads((total/'attempts.json').read_text());validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    assert validation['failed']==0 and validation['source_hash']==source_fingerprint(ROOT)
    checks=[]
    for folder in ('sm_prefit_review_v2_20261015','sm_postfit_review_v2_20261015','sm_total_tag_response_audit_20261015'):
        rows=json.loads((b/folder/'checks.json').read_text());assert all(c['passed'] for c in rows);checks+=rows
    assert json.loads((total/'summary.json').read_text())['passed']
    assert json.loads((total/'gradient_check.json').read_text())['passed']
    assert all(c['passed'] for c in json.loads((main/'restart_checks.json').read_text()))
    comparisons=list(csv.DictReader((main/'comparison.csv').open()))+list(csv.DictReader((total/'comparison.csv').open()))
    # Reconstruct each paired q from saved optima, not from hand-edited rankings.
    errors=[];hashes=set();kkts=[]
    for r in comparisons:
        folder=total if r['scenario']=='published_total_tag' else main
        null=json.loads((folder/r['scenario']/'null/fit.json').read_text())
        alt=json.loads((folder/r['scenario']/r['candidate']/'fit.json').read_text())
        for f in (null,alt):
            assert f['converged'] and f['kkt']<=5e-5
            assert f['evaluation']['local_pvalue'] is None and f['evaluation']['global_pvalue'] is None
            hashes.add(f['evaluation']['dataset_hash']);kkts.append(f['kkt'])
        q=2*(null['evaluation']['nll']-alt['evaluation']['nll']);errors.append(abs(q-float(r['q'])))
    assert len(hashes)==1 and max(errors)<1e-10 and len(led)<=90
    outputs={}
    for folder in (main,total,b/'sm_forced_neutrons_20261015',b/'sm_postfit_review_v2_20261015',b/'sm_neutron_bank_v1_20261015'):
        for p in folder.rglob('*'):
            if p.is_file():outputs[str(p.relative_to(ROOT))]=sha(p)
    for p in (ROOT/'benchmarks').glob('lz_sm_*20261015.py'):outputs[str(p.relative_to(ROOT))]=sha(p)
    for name in ('SM_ALTERNATIVES_REPORT_20261015.md','SM_CHANNEL_INVENTORY_20261015.md','SM_ALTERNATIVES_GOALS_20261015.md'):
        p=ROOT/'docs'/name;outputs[str(p.relative_to(ROOT))]=sha(p)
    write(out/'summary.json',dict(status='passed_with_explicit_scope_limits',evaluator_version=EVALUATOR_VERSION,
        source_hash=source_fingerprint(ROOT),dataset_hash=next(iter(hashes)),
        event_hash=json.loads((main/'contract.json').read_text())['event_hash'],
        background_scenarios=len(set(r['scenario'] for r in comparisons)),paired_comparisons=len(comparisons),
        frozen_DM_shapes=4,profile_starts=len(led),converged_profile_starts=sum(a['converged'] for a in led),
        retained_failed_attempts=sum(not a['converged'] for a in led),objective_calls=sum(a['optimizer_evaluations'] for a in led),
        tests=validation['passed'],tests_failed=validation['failed'],max_pair_reconstruction_error=max(errors),
        maximum_endpoint_kkt=max(kkts),numerical_checks_before_and_after_fitting=len(checks),
        real_api_calls=0,new_theory_searches=0,toys=0,inference_tier='approximate_recast',
        local_pvalue=None,global_pvalue=None,official_reproduction=False,
        numerical_checks_do_not_certify_nuclear_or_detector_systematics=True,
        preserved_historical_manifest_sha256=sha(ROOT/'logs/sm_alternatives_before_20261015/preservation.json'),
        files=outputs))
    print(json.dumps({k:v for k,v in json.loads((out/'summary.json').read_text()).items() if k!='files'},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();main(a.output)
