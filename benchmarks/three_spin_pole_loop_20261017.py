"""Fixed common scalar-pole/bubble controls across all three external spins."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import argparse
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.spin_one import VectorSpace,VectorExchange,rate as vr,unitarity_check as vu
from dm_discovery.scalar_space import ScalarSpace,ScalarExchange,rate as sr
from dm_discovery.f_grammar import FCandidate,Exchange
from dm_discovery.f_nuclear import recoil_rate as fr,SpinBank,write
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]
def run(out):
 out.mkdir(parents=True,exist_ok=False);source=source_fingerprint(ROOT);rows=[];cuts=[];waves=[]
 write(out/'protocol.json',dict(rate_relative_tolerance=5e-11,cut_relative_tolerance=1e-10,dispersion_relative_tolerance=2e-9,partial_wave_reconstruction_tolerance=2e-7,mass_GeV=1000,mediator_GeV=.8,reference_GeV=.25,coefficient_GeV_minus2=1e-6,scope='same leading scalar-density normalization, not equality of relativistic theories; shared nuclear assumptions',source_hash=source))
 bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');energy=np.array([5.,40.,150.,246.,500.]);normalization=1e-6*.25**2
 for delta in (0,350,-100):
  for kind in ('scalar_t','scalar_pair_loop_t'):
   kw=dict(kind=kind,mass_GeV=.8,proton=(.7,.3),neutron=(-.4,.8));fk=dict(kind='scalar' if kind=='scalar_t' else 'scalar_pair_self_energy',mass_GeV=.8,chi=(normalization,0.),proton=(.7,.3),neutron=(-.4,.8))
   if 'loop' in kind:kw.update(intermediate_GeV=(.2,.3),kappa_GeV=.4);fk.update(intermediate_GeV=.2,second_intermediate_GeV=.3,kappa_GeV=.4)
   common=dict(name='shared_pole',mass_GeV=1000,delta_keV=delta,reference_GeV=.25,coefficient_GeV_minus2=1e-6)
   se=ScalarExchange(**kw);s=ScalarSpace(**common,species='complex_transition' if delta else 'complex_elastic',exchanges=(se,));v=VectorSpace(**common,species=s.species,exchanges=(VectorExchange(**kw),));f=FCandidate(**common,exchanges=(Exchange(**fk),))
   a=sr(s,energy,bank);b=fr(f,energy,bank);c=vr(v,energy,bank)
   for i,e in enumerate(energy):
    scale=max(abs(a[i]),1e-40);err=max(abs(b[i]-a[i]),abs(c[i]-a[i]))/scale
    rows.append(dict(delta_keV=delta,kind=kind,energy_keV=float(e),scalar=float(a[i]),fermion=float(b[i]),vector=float(c[i]),relative_error=float(err),passed=bool(err<=5e-11)))
   if 'loop' in kind:
    L=se.loop()
    for t in (-1.,-.2,-.01):
     val=L.self_energy(t);ref=L.spacelike_dispersion(t);err=abs(val-ref)/max(abs(val),1e-30);cuts.append(dict(delta=delta,kind='dispersion',t=t,error=err,passed=bool(err<2e-9)))
    for t in (.1,.4,2.):
     r=L.cut_check(t);err=abs(r['twice_imaginary_self_energy']-r['phase_space_cut']);cuts.append(dict(delta=delta,kind='cut',t=t,error=err,passed=bool(err<1e-10),details=r))
   if delta==0:
    audit=vu(v);waves.append(dict(kind=kind,audit=audit))
 write(out/'rates.json',rows);write(out/'cuts.json',cuts);write(out/'waves.json',waves)
 if source!=source_fingerprint(ROOT):raise RuntimeError('Source changed')
 result=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,status='passed' if all(r['passed'] for r in rows+cuts) else 'failed',rate_points=len(rows),cut_dispersion_checks=len(cuts),max_rate_relative_error=max(r['relative_error'] for r in rows),maximum_partial_wave_reconstruction=max(r['reconstruction'] for w in waves for r in w['audit']['points']))
 write(out/'summary.json',result);print(result,flush=True)
 if result['status']!='passed':raise SystemExit(1)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
