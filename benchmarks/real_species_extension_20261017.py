"""Real-species channel/crossing and full-spin NR checks; no fitted data."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import argparse
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.spin_one import VectorSpace,VectorTerm,reverse_point,matching_check as vm,rate as vr
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm,matching_check as sm,rate as sr
from dm_discovery.fermion_space import FermionSpace,ComplexBlock,compile_space
from dm_discovery.f_matching import term,matching_audit
from dm_discovery.f_nuclear import SpinBank,write,recoil_rate
from dm_discovery.f_grammar import Expression
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.physics import MN_GEV
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]
def run(out):
 out.mkdir(parents=True,exist_ok=False);source=source_fingerprint(ROOT);rows=[];zero=Expression(op='constant',value=0.);one=Expression(op='constant',value=1.);bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013')
 write(out/'protocol.json',dict(source_hash=source,full_matching_tolerance=.1,scaled_matching_tolerance=1e-4,inverse_relative_tolerance=2e-10,scope='finite real scalar/vector transition and elastic Majorana constructions; no general Majorana transition'))
 for spin in (0,1):
  cls,t,m,rate=(ScalarSpace,ScalarTerm,sm,sr) if spin==0 else (VectorSpace,VectorTerm,vm,vr)
  for delta in (350.,-100.):
   for parity in ('even','odd'):
    tt=t(direction='S') if parity=='even' else t(direction='A',proton=zero,neutron=zero,proton_imag=one,neutron_imag=one)
    c=cls(name='real_transition',species='real_transition',mass_GeV=1000,delta_keV=delta,terms=(tt,))
    p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=MN_GEV,sqrt_s=1001.,cos_theta=.37)
    a=c.matrix(p);b=c.matrix(reverse_point(p),inverse=True);err=float(np.linalg.norm(b-a.conj().T)/np.linalg.norm(a))
    rates=rate(c,np.array([10.,150.,246.]),bank)
    row=dict(spin=spin,delta_keV=delta,crossing_parity=parity,candidate=c.model_dump(mode='json'),inverse_error=err,matching=m(c),scaled=m(c,True),rates=rates.tolist())
    row['passed']=err<2e-10 and bool(np.isfinite(rates).all());rows.append(row)
 for name in ('SS','AA','SP'):
  c=FermionSpace(name='majorana_'+name,mass_GeV=1000,species='Majorana',blocks=(ComplexBlock(contact=term(name)),))
  mm=matching_audit(c,compile_space(c)[0]);rates=recoil_rate(c,np.array([10.,150.,246.]),bank)
  rows.append(dict(spin=.5,delta_keV=0,structure=name,candidate=c.model_dump(mode='json'),matching=mm,rates=rates.tolist(),passed=bool(np.isfinite(rates).all())))
 write(out/'checks.json',rows)
 write(out/'summary.json',dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,status='passed' if all(r['passed'] for r in rows) else 'failed',cases=len(rows),max_inverse_error=max(r.get('inverse_error',0) for r in rows),max_matching_error=max(r['matching']['maximum_relative_error'] for r in rows)))
 if source!=source_fingerprint(ROOT) or not all(r['passed'] for r in rows):raise RuntimeError('Audit failed')
 print('passed',len(rows),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
