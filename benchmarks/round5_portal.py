"""Independent formulas for the single d5 SM portal, plus its forward chain.

Shared hadronic central values/Helm assumptions do not validate nuclear physics.
The reference does not call the production matching table or halo/rate functions.
"""
from pathlib import Path
import argparse,csv,json,math
import numpy as np
from scipy.integrate import quad
from scipy.special import erf
from dm_discovery.sm_portal import HiggsPortalSpec,compile_portal,portal_amplitude,evaluate_portal
from dm_discovery.detector import synthetic_dataset
from dm_discovery.physics import recoil_rate,MN_GEV,GEV2_CM2
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
from round5_physics import reference_rate

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
T={'algebra_relative':2e-13,'amplitude_relative':1e-12,'rate_relative':3e-7,'counts_relative':.002,
   'algebra_absolute':1e-40,'rate_absolute':1e-16,'counts_absolute':1e-10}
(out/'predeclared_tolerances.json').write_text(json.dumps(T,indent=2)+'\n')
rows=[]
def add(kind,C,x,actual,reference,rel,absolute,units,source):
    error=abs(actual-reference)
    rows.append(dict(benchmark=kind,input=f'C={C};{x}',calculated=float(actual),reference=float(reference),
      absolute_error=float(error),relative_error=float(error/abs(reference)) if reference else None,
      relative_tolerance=rel,absolute_tolerance=absolute,units=units,source=source,
      status='pass' if error<=absolute+rel*abs(reference) else 'fail'))
source='arXiv:1404.2283 Eqs2.1-2.3/6.4 with opposite portal sign; 1708.02245v2 Eqs2-5 and fixed light scalar inputs'
data=synthetic_dataset(51,50000,0,analysis_id='round5-SM-independent-forward')
for C in [0.,.2,.5]:
    spec=HiggsPortalSpec(wilson=C);_,nr,a=compile_portal(spec)
    mass=50+C*246**2/2000;fN=2/9+7/9*.095
    cp=C/1000*MN_GEV*fN/125.1**2
    add('portal_mass',C,'m0=50;Lambda=1000',nr.mass_GeV,mass,T['algebra_relative'],T['algebra_absolute'],'GeV',source)
    add('portal_c1',C,'LO trace anomaly',nr.terms[0].proton,cp,T['algebra_relative'],T['algebra_absolute'],'GeV^-2',source)
    mu=mass*MN_GEV/(mass+MN_GEV)
    sigma=mu**2*nr.terms[0].proton**2/math.pi*GEV2_CM2
    ref_sigma=(mu/125.1**2)**2*(MN_GEV*fN*C/1000)**2/math.pi*GEV2_CM2
    add('portal_sigma_SI',C,'q=0',sigma,ref_sigma,T['algebra_relative'],0.,'cm^2',source)
    momentum=.01;theta=1.;q2=2*momentum**2*(1-math.cos(theta))
    amplitude=float(np.sum(np.abs(portal_amplitude(spec,momentum,theta))**2)/4)
    ref_amp=(C/1000*MN_GEV*fN/(125.1**2+q2))**2*(4*mass**2+q2)*(4*MN_GEV**2+q2)
    add('portal_relativistic_amplitude',C,'p=.01GeV;theta=1',amplitude,ref_amp,T['amplitude_relative'],T['algebra_absolute'],'dimensionless spin-averaged |M|^2','independent Dirac trace, tree propagator; '+source)
    for e,value in zip([1.,10.,38.],recoil_rate([1.,10.,38.],nr)):
        ref=reference_rate(e,mass,cp,cp,'O1',spec.halo)
        add('portal_rate',C,f'E={e}',value,ref,T['rate_relative'],T['rate_absolute'],'events/kg/day/keV','independent km/s integral and trigonometric Helm; shared assumptions; '+source)
    ev=evaluate_portal(spec,data)
    (out/f'forward_C_{C}.json').write_text(json.dumps(ev,indent=2)+'\n')
    for i in [0,6,13]:
        lo,hi=data['edges_keV'][i:i+2]
        def integrand(e):
            migration=(erf((hi-e)/(.7*math.sqrt(2)))-erf((lo-e)/(.7*math.sqrt(2))))/2
            eff=.8/(1+math.exp(-(e-3)/.6))
            return reference_rate(e,mass,cp,cp,'O1',spec.halo)*migration*eff*50000
        ref=quad(integrand,.05,38,epsabs=1e-10,epsrel=2e-7,points=[lo,hi])[0]
        add('portal_expected_bin',C,f'bin={i}',ev['forward']['signal_by_bin'][i],ref,T['counts_relative'],T['counts_absolute'],'events; finite synthetic source','independent quadrature of stated synthetic response; '+source)
with (out/'benchmark_comparison.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
summary=dict(status='passed' if all(r['status']=='pass' for r in rows) else 'failed',inference_tier='synthetic_test',
 analysis_id=data['analysis_id'],dataset_hash=data['dataset_hash'],evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
 comparisons=len(rows),structures=1,fitted_parameters=0,physics_rate_calls=6,fixture_generation_physics_calls=1,
 exact_free_nucleon_amplitude_calls=3,max_relative_error_by_benchmark={k:max((r['relative_error'] or 0) for r in rows if r['benchmark']==k) for k in {r['benchmark'] for r in rows}},
 maximum_contact_propagator_relative_correction_on_q_le_0_1_GeV=.1**2/125.1**2,
 limitations='One fixed CP-even Dirac d5 invariant, tree EW and LO QCD one-body matching. No nuclear uncertainty/RG/NLO precision claim; null is a known exact zero.',global_pvalue=None)
(out/'dataset.json').write_text(json.dumps(data,indent=2)+'\n')
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2));assert summary['status']=='passed'
