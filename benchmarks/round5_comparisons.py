"""Assemble pointwise benchmark rows without changing any original result."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parents[1]
rows=[]
def read_csv(path):
    with (ROOT/path).open() as f:return list(csv.DictReader(f))
for directory in ['round5_physics_verified','round5_portal_final']:
    path=f'benchmarks/{directory}/benchmark_comparison.csv'
    for r in read_csv(path):rows.append({**r,'inference_tier':'synthetic_test','original_artifact':path})
x='benchmarks/round5_xenon_final'
t=json.loads((ROOT/x/'predeclared_tolerances.json').read_text())
def add(kind,inputs,a,b,tolerance,units,artifact,status=None):
    error=abs(a-b);relative=error/abs(b) if b else None
    rows.append(dict(benchmark=kind,input=inputs,calculated=a,reference=b,absolute_error=error,relative_error=relative,
      relative_tolerance=tolerance,absolute_tolerance=0 if tolerance is not None else None,units=units,
      source='XENON collaboration official public-data-linked commit e4632582c5e17187c29f04f8bede7ed09c10c79d; arXiv:2210.07231',
      status=status or ('pass' if error<=tolerance*abs(b) else 'fail'),inference_tier='approximate_recast',original_artifact=artifact))
for r in read_csv(x+'/expected_counts_comparison.csv'):
    add('XENON_SI50_expected',r['observed_bin'],float(r['independent_expected']),float(r['upstream_expected']),t['counts_relative'],'events at sigma=1e-45cm2',x+'/expected_counts_comparison.csv')
for r in read_csv(x+'/limit_comparison.csv'):
    add('XENON_SI50_limit_reference',r['method'],float(r['independent_limit_cm2']),float(r['upstream_limit_cm2']),t['limit_relative'],'cm2',x+'/limit_comparison.csv')
    add('XENON_SI50_limit_published',r['method'],float(r['independent_limit_cm2']),float(r['published_full_analysis_limit_cm2']),t['published_limit_relative'],'cm2',x+'/limit_comparison.csv')
for r in read_csv(x+'/project_rate_common_domain.csv'):
    add('project_XENON_rate_diagnostic',r['energy_keV'],float(r['project_events_tonne_year_keV']),float(r['public_template']),None,'events/tonne/year/keV',x+'/project_rate_common_domain.csv','diagnostic_only_unreconciled_conventions')
fields=list(rows[0])
assert all(set(r)==set(fields) for r in rows)
with (ROOT/'benchmark_comparison.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
print(json.dumps({'rows':len(rows),'statuses':{s:sum(r['status']==s for r in rows) for s in {r['status'] for r in rows}}}))
