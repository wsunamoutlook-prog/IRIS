"""Fixed 50-GeV SI public-template recast; no event-level likelihood claim.

Independent integration/interpolation against unmodified collaboration code.
Full published response support is used. The project low-energy rate is only
a separate common-domain diagnostic; it is NOT extrapolated into this fit.
"""
from pathlib import Path
import argparse,csv,hashlib,json,os,sys
import numpy as np
from scipy.integrate import trapezoid
from scipy.optimize import brentq
from scipy.interpolate import interp1d
from scipy.stats import chi2
ROOT=Path(__file__).resolve().parents[1]
source=next((ROOT/'data/acquisition_round5_xenon/source').iterdir())
sys.path[:0]=[str(ROOT/'.runtime/xenon-benchmark'),str(source)]
os.environ['PYTHONDONTWRITEBYTECODE']='1'
sys.dont_write_bytecode=True
os.environ['MPLCONFIGDIR']=str(ROOT/'logs/round5/xenon_mpl')
os.environ['MPLBACKEND']='Agg'
from xe_likelihood import Spectrum,BinwiseInference
import xe_likelihood.binwise_inference as upstream_module
from dm_discovery.schemas import ModelSpec,Term,digest
from dm_discovery.physics import recoil_rate,MN_GEV,GEV2_CM2
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
# Compatibility bridge only: the 2021 code passes a one-element ndarray as
# brentq's lower bound, rejected by current SciPy. Preserve the original source
# files and all upstream likelihood/optimizer logic; coerce scalar arguments.
def scalar_brentq(function,a,b,*args,**kwargs):
    return brentq(lambda x: float(np.asarray(function(x)).item()),
                  float(np.asarray(a).item()),float(np.asarray(b).item()),*args,**kwargs)
upstream_module.brentq=scalar_brentq
tol=dict(counts_relative=5e-5,limit_relative=.005,published_limit_relative=.10,
         motivation='Numerical integration/1000-point likelihood interpolation tolerance; published method reports typical heavy-WIMP agreement within 10%, arXiv:2210.07231.')
(out/'predeclared_tolerances.json').write_text(json.dumps(tol,indent=2)+'\n')
base=source/'xe_likelihood/data/xe1t_nr_1ty_result'
mm=json.loads((base/'XENON1T_binwise_NR_MM.json').read_text())
ll=json.loads((base/'XENON1T_binwise_NR_LL.json').read_text())
threshold=json.loads((base/'threshold_using_lines_90pct.json').read_text())
template=source/'xe_likelihood/data/ancillary_data/dRdE_wimp_SI_50GeV_10-45.csv'
published=source/'xe_likelihood/data/ancillary_data/xenon1t_1ty.csv'
energy,rate=np.loadtxt(template,delimiter=',').T
def edges(axis):return np.round(np.linspace(axis['low_edge'],axis['high_edge'],axis['N']),6)
true_edges=edges(mm['Xedges']);observed_edges=edges(mm['Yedges']);s_edges=edges(ll['Yedges'])
signals=(s_edges[:-1]+s_edges[1:])/2
M=np.asarray(mm['Z']['Data']['0']);LL=np.asarray(ll['Z']['Data']['0'])
assert np.array_equal(observed_edges,edges(ll['Xedges']))
assert true_edges[0]>=energy.min() and true_edges[-1]<=energy.max()
assert M.shape==(len(true_edges)-1,len(observed_edges)-1) and np.all(M>=0) and np.all(M.sum(axis=1)<=1+1e-12)
def integral(a,b):
    x=np.r_[a,energy[(energy>a)&(energy<b)],b]
    return float(trapezoid(np.interp(x,energy,rate),x))
true_counts=np.array([integral(a,b) for a,b in zip(true_edges[:-1],true_edges[1:])])
expected=true_counts@M
upstream=BinwiseInference.from_xenon1t_sr(Spectrum.from_wimp(50))
ref=upstream.spectrum_in_reconstructed_bins
error=np.max(np.abs(expected-ref)/np.maximum(np.abs(ref),1e-12))
assert error<=tol['counts_relative']
# Each bin curve is piecewise linear in signal; global knots enumerate the
# exact minimum of their sum, with no arbitrary unbounded extrapolation.
maximum=signals[-1]/expected.max()
knots=np.unique(np.r_[0.,maximum,*[signals/m for m in expected if m>0]])
knots=knots[(knots>=0)&(knots<=maximum)]
def raw_stat(strength):return float(sum(np.interp(strength*m,signals,row) for m,row in zip(expected,LL)))
vals=np.array([raw_stat(x) for x in knots]);best=float(knots[np.argmin(vals)]);minimum=float(vals.min())
def crossing(asymptotic):
    def equation(x):
        threshold_value=chi2.isf(.1,1) if asymptotic else float(np.interp(x*expected.sum(),threshold['X']['Data'],threshold['Y']['Data'],right=chi2.isf(.1,1)))
        return raw_stat(x)-minimum-threshold_value
    return brentq(equation,best,maximum,xtol=1e-12)
rows=[]
for asymptotic in [True,False]:
    actual=crossing(asymptotic);official=float(upstream.compute_ul(asymptotic=asymptotic))
    rows.append(dict(method='asymptotic' if asymptotic else 'conservative_Neyman_envelope',
      independent_limit_cm2=actual*1e-45,upstream_limit_cm2=official*1e-45,
      relative_error=abs(actual/official-1),predeclared_tolerance=tol['limit_relative']))
    assert rows[-1]['relative_error']<=tol['limit_relative']
official_table=np.loadtxt(published,delimiter=',',skiprows=1)
published_50=float(official_table[official_table[:,0]==50,1][0])
for row in rows:
    row['published_full_analysis_limit_cm2']=published_50
    row['difference_from_full_analysis']=row['independent_limit_cm2']/published_50-1
    row['within_declared_10pct']=abs(row['difference_from_full_analysis'])<=tol['published_limit_relative']
# Retain any discrepancy; no retuning of detector/likelihood or tolerance.
with (out/'limit_comparison.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
with (out/'expected_counts_comparison.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['observed_bin','independent_expected','upstream_expected','absolute_error'])
    w.writerows((i,float(x),float(y),float(abs(x-y))) for i,(x,y) in enumerate(zip(expected,ref)))
# Scope-limited diagnostic of our own nuclear rate. Published template's full
# generation conventions are not all supplied in CSV: do not call it a proof.
mu=50*MN_GEV/(50+MN_GEV);coefficient=np.sqrt(np.pi*1e-45/(mu*mu*GEV2_CM2))
model=ModelSpec(terms=(Term(operator='O1',proton=coefficient,neutron=coefficient),))
points=np.array([1.,3.,5.,10.,20.,30.,38.]);ours=recoil_rate(points,model)*1000*365.25
with (out/'project_rate_common_domain.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['energy_keV','project_events_tonne_year_keV','public_template','relative_difference','interpretation'])
    w.writerows((e,a,b,a/b-1,'diagnostic_only_unreconciled_template_generation_conventions') for e,a,b in zip(points,ours,np.interp(points,energy,rate)))
dataset_hash=digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [base/'XENON1T_binwise_NR_MM.json',base/'XENON1T_binwise_NR_LL.json',base/'threshold_using_lines_90pct.json',template,published]})
summary=dict(status='completed_fixed_template_comparison',analysis_id='round5-XENON1T-50GeV-SI-public-template',
 inference_tier='approximate_recast',dataset_hash=dataset_hash,evaluator_version='xenon-binwise-independent-reference-v1',
 project_evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),upstream_commit=source.name.rsplit('-',1)[1],
 upstream_compatibility='Runtime brentq scalar coercion only; unmodified source files. Initial failure retained in logs/round5/xenon_fixed_initial.log.',
 true_energy_support_keV=[float(true_edges[0]),float(true_edges[-1])],response_includes_efficiency=True,
 counts_comparison_max_relative_error=float(error),expected_events_at_1e_minus45=float(expected.sum()),
 observed_bins=len(expected),comparisons=rows,best_cross_section_cm2=best*1e-45,global_pvalue=None,
 physics_calls=1,statistics='two finite fixed-model limit computations; no structure search or new toys',
 signal_source='Unmodified official 50-GeV SI template over entire response support; project rate only compared on [1,38]keV',
 limitations='Public binwise approximate likelihood and provided Neyman threshold. Not full event-level reconstruction; does not validate project nuclear/detector engine at high energy; no LZ data or joint combination.',
 preflight=dict(data='official collaboration-linked versioned tables',signal='official fixed SI50 template covers full migration input',
 detector='official migration matrix includes efficiency',inference='official approximate binwise statistical representation only'),
 sources=['https://xenonexperiment.org/public-data/','https://arxiv.org/abs/2210.07231','https://arxiv.org/abs/1805.12562'])
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
