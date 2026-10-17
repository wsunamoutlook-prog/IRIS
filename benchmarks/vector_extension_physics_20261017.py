"""Independent Lorentz/spin checks and NR convergence, never an LZ refit."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import argparse
from types import SimpleNamespace
import numpy as np
from dm_discovery.spin_one import VectorSpace,VectorTerm,VectorContact,matching_check
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.physics import MN_GEV
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    write(out/'protocol.json',dict(lorentz_spin_sum_relative_tolerance=2e-8,dimension_rescaling_tolerance=2e-12,physical_NR_tolerance=.1,
        scaled_NR_tolerance=1e-4,scope='spin algebra and low-velocity expansion; not experimental validation',runner_sha256=sha(Path(__file__))))
    v=np.array([.32,-.17,.23]);g=1/np.sqrt(1-v@v);B=np.eye(4)
    B[0,0]=g;B[0,1:]=B[1:,0]=-g*v;B[1:,1:]+=(g-1)*np.outer(v,v)/(v@v)
    rows=[];matches=[];labels=[(a,b) for a in 'IRQ' for b in 'SPVA']+[('JA','S'),('JV','S'),('TA','S'),('TV','S'),('regular_Vk','S')]
    for delta in (0,350,-100):
        for D,N in labels:
            c=VectorSpace(name='audit',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',terms=((VectorTerm(contact=VectorContact(nucleon='V',momenta=('k',),pairs=((0,2),(1,3)),component='hermitian')) if D=='regular_Vk' else VectorTerm(tensor=D,direction=N)),))
            p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=MN_GEV,sqrt_s=1001.,cos_theta=.31)
            vectors=p.vectors()@B.T
            pp=SimpleNamespace(m_chi=p.m_chi,m_chi_out=p.m_chi_out,m_target=p.m_target,s=p.s,t=p.t,vectors=lambda:vectors)
            a=np.sum(abs(c.matrix(p))**2);b=np.sum(abs(c.matrix(pp))**2);error=float(abs(a-b)/a)
            scale=7.;pp=SimpleNamespace(m_chi=p.m_chi*scale,m_chi_out=p.m_chi_out*scale,m_target=p.m_target*scale,
                s=p.s*scale**2,t=p.t*scale**2,vectors=lambda:p.vectors()*scale)
            cc=c.model_copy(update={'reference_GeV':c.reference_GeV*scale,'coefficient_GeV_minus2':c.coefficient_GeV_minus2/scale**2})
            dimension_error=float(np.linalg.norm(cc.matrix(pp)-c.matrix(p))/np.linalg.norm(c.matrix(p)))
            rows.append(dict(delta_keV=delta,tensor=D,nucleon_current=N,lorentz_spin_sum_relative_error=error,dimension_rescaling_error=dimension_error))
            matches.append(dict(delta_keV=delta,tensor=D,nucleon_current=N,physical=matching_check(c),scaled=matching_check(c,True)))
    write(out/'lorentz.json',rows);write(out/'matching.json',matches)
    result=dict(status='passed' if max(r['lorentz_spin_sum_relative_error'] for r in rows)<2e-8 and max(r['dimension_rescaling_error'] for r in rows)<2e-12 else 'failed',
        source_hash=source_fingerprint(Path(__file__).resolve().parents[1]),evaluator_version=EVALUATOR_VERSION,
        inference_tier='synthetic_test',observations_used=False,dataset_hash=None,cases=len(rows),
        max_lorentz_error=max(r['lorentz_spin_sum_relative_error'] for r in rows),
        max_dimension_rescaling_error=max(r['dimension_rescaling_error'] for r in rows),
        max_NR_error=max(r['physical']['maximum_relative_error'] for r in matches),
        max_scaled_NR_error=max(r['scaled']['maximum_relative_error'] for r in matches))
    write(out/'summary.json',result);print(result)
    if result['status']!='passed':raise SystemExit('Lorentz check failed')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
