"""Bounded independent amplitude benchmark; no fits, no experimental data writes."""
import argparse,json,hashlib,sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from known_model_reference_20261018 import bilinear,polarization,vector,axion_ps_reference,ETA
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.known_models import portal_benchmarks,higgsino_transition
from dm_discovery.amplitude_space import ElasticPoint
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.f_grammar import FCandidate,Exchange,candidate_audit
from dm_discovery.f_matching import compile_nr,matching_audit
from dm_discovery.scalar_space import compile_space,matching_check as smatch,unitarity_check as sunit
from dm_discovery.spin_one import compile_space_vector,matching_check as vmatch,unitarity_check as vunit
from dm_discovery.derivative_born import DerivativeScalarBorn
from dm_discovery.amplitude_numerics import PhysicalPole,NumericalAmplitudeError,t_denominator,fermion_denominator,coherent_sum
from dm_discovery.physics import MN_GEV,GEV2_CM2
from dm_discovery.lz_recast import GF_GEV_MINUS2
from dm_discovery.f_nuclear import SpinBank,recoil_rate

parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('--grid',type=int,choices=[1,2],default=1);parser.add_argument('--partial-waves',action='store_true')
a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=False)
root=Path(__file__).resolve().parents[1]
protocol=dict(runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),reference_sha256=hashlib.sha256(Path(__file__).with_name('known_model_reference_20261018.py').read_bytes()).hexdigest(),evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(root),inference_tier='synthetic_test',dataset_hash=None,experimental_data_used=False,
 grid=a.grid,tolerances=dict(full_spin=1e-10,trace=1e-10,F=1e-8,NR=2e-7,precision=1e-20),partial_waves=a.partial_waves)
(a.output/'protocol.json').write_text(json.dumps(protocol,indent=2))
rows=[];charts=[];nr={};waves={};cards={}
def check(model,kind,error,tol,**kw):rows.append(dict(model=model,kind=kind,error=float(error),tolerance=tol,passed=bool(error<=tol),**kw))
def rel(x,y):
 n=np.linalg.norm(y)
 if n==0:return float(np.linalg.norm(x)) if not np.any(x) else float('inf')
 return float(np.linalg.norm(x-y)/n)
def capture(card,p,N):
 d=card.f_vector(p,N)
 if d['F'] is not None:
  from dm_discovery.amplitude_space import chart as fc
  from dm_discovery.spin_zero import scalar_chart
  from dm_discovery.spin_one import chart as vc
  A=fc(p) if isinstance(card,FCandidate) else scalar_chart(p) if card.__class__.__name__=='ScalarSpace' else vc(p,card.reference_GeV)
  check(card.name,'F_reconstruction',rel(A@d['F'],card.matrix(p,N).ravel()),1e-8)
 else:charts.append(dict(model=card.name,status=d['status'],momentum=float(p.momentum),cos_theta=p.cos_theta))

momenta=(0.,.001,.02,.1,.3,1.) if a.grid==1 else (0.,.003,.037,.17,.48,.77)
angles=(-1.,-.4,.2,.85,1.) if a.grid==1 else (-1.,-.73,-.11,.49,.94,1.)
scalar,fermion,vec=portal_benchmarks()
gv=2e6/5000*np.sin(.02)*np.cos(.02)
for card,spin in ((scalar,0),(fermion,.5),(vec,1)):
 cards[card.name]=card.model_dump(mode='json')
 for mom in momenta:
  for z in angles:
   p=ElasticPoint(m_chi=1000.,m_target=MN_GEV,momentum=mom,cos_theta=z);v=p.vectors();sn=bilinear(v[3],v[1],np.eye(4))
   for N,fN in [('proton',.30),('neutron',.32)]:
    gn=fN*MN_GEV/246
    pref=(.1*246 if spin==0 else .1 if spin==.5 else gv)*gn/(125.1**2-p.t)
    if spin==1:pref=gv*gn*(1/(125.1**2-p.t)-1/(500.**2-p.t))
    if spin==0:ref=pref*sn;trace=pref**2*(4*MN_GEV**2-p.t)
    elif spin==.5:ref=pref*np.kron(bilinear(v[2],v[0],np.eye(4)),sn);trace=pref**2*(4e6-p.t)*(4*MN_GEV**2-p.t)
    else:
     pol=-polarization(v[2]).conj().T@(ETA[:,None]*polarization(v[0]));ref=pref*np.kron(pol,sn)
     trace=pref**2*(4*MN_GEV**2-p.t)*(1-p.t/(3e6)+p.t*p.t/(12e12))
    got=card.matrix(p,N);check(card.name,'independent_spin_matrix',rel(got,ref),1e-10,p=mom,z=z,nucleon=N)
    check(card.name,'analytic_spin_trace',abs(np.sum(abs(got)**2)/(2*(2*spin+1))/trace-1),1e-10)
    capture(card,p,N)
 # Independent threshold cross section, including scalar/vector 1/(4mDM²).
 p=ElasticPoint(m_chi=1000.,m_target=MN_GEV,momentum=0.,cos_theta=1.)
 sigma=np.sum(abs(card.matrix(p))**2)/(2*(2*spin+1))/(16*np.pi*(1000+MN_GEV)**2)*GEV2_CM2
 mu=1000*MN_GEV/(1000+MN_GEV);gn=.30*MN_GEV/246
 c1=(.1*246/(2000) if spin==0 else .1 if spin==.5 else gv/2000)*gn/(125.1**2)
 if spin==1:c1=gv/2000*gn*(1/125.1**2-1/500.**2)
 check(card.name,'analytic_threshold_cross_section',abs(sigma/(mu*mu*c1*c1/np.pi*GEV2_CM2)-1),1e-10,sigma_cm2=sigma)
 ts=-np.array([.005,.05,.15,.3,.45])**2
 expected=(.1*246/2000 if spin==0 else .1 if spin==.5 else gv/2000)*np.array([.30,.32])[None,:]*MN_GEV/246/(125.1**2-ts[:,None])
 if spin==1:expected=gv/2000*np.array([.30,.32])[None,:]*MN_GEV/246*(1/(125.1**2-ts[:,None])-1/(500.**2-ts[:,None]))
 if spin==0:fn=compile_space(card);matched=fn(ts)[:,0,:];nr[card.name]=smatch(card)
 elif spin==.5:fn,_=compile_nr(card);matched=fn(ts)[:,0,:];nr[card.name]=matching_audit(card,fn)
 else:fn=compile_space_vector(card);matched=fn(ts)[:,0,0,:];nr[card.name]=vmatch(card)
 check(card.name,'independent_NR_coefficient',rel(matched,expected),2e-7)
 # Change the mass unit, not the physical benchmark (dimensionless M invariant).
 r=2.;scaled=card.model_copy(update={'mass_GeV':2000.,'reference_GeV':card.reference_GeV*r,'coefficient_GeV_minus2':card.coefficient_GeV_minus2/r**2,'exchanges':tuple(e.model_copy(update={'mass_GeV':e.mass_GeV*r}) for e in card.exchanges)})
 p=ElasticPoint(m_chi=1000.,m_target=MN_GEV,momentum=.17,cos_theta=.29);v=p.vectors()
 pp=SimpleNamespace(m_chi=2000.,m_target=MN_GEV*r,s=p.s*r*r,t=p.t*r*r,vectors=lambda:v*r)
 check(card.name,'dimension_zero',rel(scaled.matrix(pp),card.matrix(p)),1e-10)
 if a.partial_waves:waves[card.name]=sunit(card) if spin==0 else candidate_audit(card) if spin==.5 else vunit(card)

for delta in (350.,-350.):
 for axial in (None,(1.36,-1.18)):
  c=higgsino_transition(delta_keV=delta,axial_charges=axial);name=f'Higgsino_{delta}_{"V" if axial is None else "VA"}';cards[name]=c.model_dump(mode='json')
  for kinetic in ((.001,.01,.1) if a.grid==1 else (.003,.027,.065)):
   for z in angles:
    p=TransitionPoint(m_chi=1080.,m_chi_out=1080.+delta*1e-6,m_target=MN_GEV,sqrt_s=max(1080.,1080.+delta*1e-6)+MN_GEV+kinetic,cos_theta=z)
    v=p.vectors();rev=SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=MN_GEV,s=p.s,t=p.t,vectors=lambda:v[[2,3,0,1]])
    for N in ('proton','neutron'):
     check(name,'independent_spin_matrix',rel(c.matrix(p,N),1j*np.sign(delta)*vector(p,c.exchanges[0],N)),1e-10)
     check(name,'inverse_Hermiticity',rel(c.matrix(rev,N),c.matrix(p,N).conj().T),1e-10)
     capture(c,p,N)
  fn,_=compile_nr(c);nr[name]=matching_audit(c,fn)
  if axial is None:
   old=c.model_copy(update={'species':'Dirac'});bank=SpinBank(root/'benchmarks/f_spin_bank_20261013')
   energies=np.array([5.,40.,150.,248.,400.]);oldrate=recoil_rate(old,energies,bank);newrate=recoil_rate(c,energies,bank)
   check(name,'legacy_coherent_Xe_rate_preserved',rel(newrate,oldrate),1e-10)
  if a.partial_waves:waves[name]=candidate_audit(c)
mu=1080*MN_GEV/(1080+MN_GEV);sigma=mu*mu*(GF_GEV_MINUS2/np.sqrt(2))**2/np.pi*GEV2_CM2
check('Higgsino_normalization','vectorlike_reference',abs(sigma/7.4e-39-1),.01,sigma_cm2=sigma,older_formula_ratio=4.)

# Dark photon is the mediator, not the incoming particle.
dp=FCandidate(name='dark_photon_mediator',mass_GeV=1000.,exchanges=(Exchange(kind='vector',mass_GeV=.3,chi=(.3,0.),proton=(1e-4*np.sqrt(4*np.pi/137.035999084),0.),neutron=(0.,0.)),))
cards[dp.name]=dp.model_dump(mode='json')
for mom in momenta:
 for z in angles:
  p=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=mom,cos_theta=z)
  check(dp.name,'independent_spin_matrix',rel(dp.matrix(p),vector(p,dp.exchanges[0],'proton')),1e-10)
  check(dp.name,'zero_point_neutron_charge',float(np.max(abs(dp.matrix(p,'neutron')))),0.)

born=DerivativeScalarBorn(proton_GeV_inv=-.47/2e12,neutron_GeV_inv=-.02/2e12)
for mom in ((.01,.03,.1,5.7e-18) if a.grid==1 else (.007,.052,.19,1.14e-17)):
 for z in angles:
  p=ElasticPoint(m_chi=5.7e-15,m_target=MN_GEV,momentum=mom,cos_theta=z)
  for N in ('proton','neutron'):
   mat,diagnostic=born.matrix_with_audit(p,N);ref,ref_audit=axion_ps_reference(p,getattr(born,N+'_GeV_inv'),diagnostics=True)
   check('derivative_Born_only','independent_ps_poles_plus_contact',rel(mat,ref),1e-10,p=mom,z=z,nucleon=N,**ref_audit)
   check('derivative_Born_only','diagram_normalized_residual',float(np.linalg.norm(mat-ref))/ref_audit['diagram_norm'],1e-10)
   check('derivative_Born_only','precision_refinement',diagnostic['relative_precision_change'],1e-20)

for scale in (1e-6,1.,1e6):
 m=5.7e-15*scale;n=MN_GEV*scale;p=ElasticPoint(m_chi=m,m_target=n,momentum=m*.001,cos_theta=.2)
 exact=-m*m-2*(np.hypot(m,m*.001)*np.hypot(n,m*.001)+(m*.001)**2)
 check('pole_classification','small_resolved_denominator',abs(fermion_denominator(p,n,'s')/exact-1),1e-10)

for name,w in waves.items():
 if 'largest' in w:
  check(name,'necessary_partial_wave_bound',w['largest'],.5)
 else:
  for channel,v in w['partial_waves'].items():
   for row in v['points']:
    check(name,'necessary_partial_wave_bound',row['max_abs_eigenvalue'],.5)
    check(name,'partial_wave_numerics_resolved',0. if row['status']!='numerical_unresolved' else 1.,0.)

# These are retained-order free-nucleon checks, not a nuclear error estimate.
for name,r in nr.items():
 error=r.get('maximum_relative_error',r.get('maximum'))
 if error is not None:check(name,'physical_NR_truncation_remainder',error,.1)

summary=dict(protocol=protocol,checks=len(rows),failed=[r for r in rows if not r['passed']],groups={},coordinate_degenerate_count=len(charts),
 unsupported=['complete_QCD_axion_and_chiral_matching','dark_photon_DM_absorption_and_atomic_response','generic_Majorana_transition_grammar','Higgsino_elastic_EW_loops_charged_states_relic_density','arbitrary_internal_cancellation_identities','all_energy_all_channel_unitarity'])
for r in rows:
 key=r['model']+'/'+r['kind'];g=summary['groups'].setdefault(key,dict(count=0,maximum_error=0.,passed=True))
 g['count']+=1;g['maximum_error']=max(g['maximum_error'],r['error']);g['passed'] &= r['passed']
summary['status']='passed_declared_scope' if not summary['failed'] else 'failed'
for name,value in [('summary',summary),('pointwise',rows),('coordinate_status',charts),('matching',nr),('partial_waves',waves),('cards',cards)]:
 (a.output/(name+'.json')).write_text(json.dumps(value,indent=2))
print(json.dumps(summary,indent=2))
if summary['failed']:sys.exit(1)
