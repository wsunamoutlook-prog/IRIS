"""Closed angular projection for the D<=8 scalar contact space.

At fixed s, every generic covariant is K_a(s) d^(1/2)(theta). A linear
polynomial F gives only J=1/2,3/2. This is independent of angular quadrature.
"""
from pathlib import Path
import argparse,json
import numpy as np
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm,contact_slots
from dm_discovery.spin_zero import project_scalar
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.f_grammar import Expression
from dm_discovery.physics import MN_GEV
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]

def waves(card,energy,nucleon='proton'):
    if card.exchanges or card.max_dimension>8:raise ValueError('Closed contact projection is limited to D<=8')
    n=MN_GEV;m=card.mass_GeV;mb=m+card.delta_keV*1e-6;w=max(m,mb)+n+energy
    p=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=0.)
    pi,po=p.momentum,p.momentum_out;Ei,Eo=np.hypot(n,pi),np.hypot(n,po);ai,ao=np.sqrt(Ei+n),np.sqrt(Eo+n)
    rho=np.array([1.,-1.]);ri=rho[None,:];ro=rho[:,None]
    S=ao*ai-ro*ri*pi*po/(ao*ai)
    P=1j*(ri*pi*ao/ai-ro*po*ai/ao)
    V=2*w*(ao*ai+ro*ri*pi*po/(ao*ai))-2*n*S
    A=2*w*(ri*pi*ao/ai+ro*po*ai/ao)
    # The target momentum is opposite the scalar momentum. The rotation(pi)
    # helicity convention and d_{mu_i,mu_f} give a minus sign for off-diagonal
    # entries relative to the simple two-spinor overlap.
    K=np.stack([(m+mb)*S,(m+mb)*P,V,A])*(ro*ri)[None,:,:]
    F0=card.f_vector(p,nucleon)['F'];F1=card.f_vector(p.model_copy(update={'cos_theta':1.}),nucleon)['F']-F0
    P0=np.einsum('a,aij->ij',F0,K);P1=np.einsum('a,aij->ij',F1,K)
    beta=np.sqrt(2*pi/w*2*po/w);sign=ro*ri
    return np.stack([beta/(32*np.pi)*(P0+sign*P1/3),beta/(96*np.pi)*P1])

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output;out.mkdir(parents=True,exist_ok=False)
    write(out/'protocol.json',dict(closed_projection_relative=2e-9,higher_J_relative=2e-9,source_hash=source_fingerprint(ROOT),runner_sha256=sha(Path(__file__)),
        exact_claim='angular truncation at J=3/2 for D<=8 contacts; no continuum energy/loop certificate'))
    rows=[]
    for delta in (0.,350.,-350.):
        for slot in contact_slots(8):
            expr=Expression(op='x') if slot['t_power'] else Expression(op='y') if slot['crossing_power'] else Expression(op='constant',value=1.)
            c=ScalarSpace(name='angular',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',
                terms=(ScalarTerm(direction=slot['direction'],proton=expr,neutron=expr),))
            for energy in (.001,.023,.1):
                exact=waves(c,energy);numeric,_=project_scalar(lambda p:c.matrix(p),c.mass_GeV,c.mass_GeV+delta*1e-6,MN_GEV,
                    max(c.mass_GeV,c.mass_GeV+delta*1e-6)+MN_GEV+energy,j_max=4.5,order=64)
                scale=np.linalg.norm(numeric);err=float(np.linalg.norm(exact-numeric[:2])/scale);high=float(np.linalg.norm(numeric[2:])/scale)
                rows.append(dict(delta_keV=delta,slot=slot,energy=energy,relative_error=err,higher_J_relative=high,passed=err<2e-9 and high<2e-9))
    write(out/'points.json',rows);summary=dict(status='passed' if all(r['passed'] for r in rows) else 'failed',comparisons=len(rows),
      maximum_closed_projection_error=max(r['relative_error'] for r in rows),maximum_higher_J_residual=max(r['higher_J_relative'] for r in rows),
      source_hash=source_fingerprint(ROOT),inference_tier='synthetic_test',dataset_hash=None)
    write(out/'summary.json',summary);print(json.dumps(summary,indent=2))
    if summary['status']!='passed':raise SystemExit(1)
if __name__=='__main__':main()
