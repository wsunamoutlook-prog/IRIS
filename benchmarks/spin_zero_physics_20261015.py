"""Reproduce the bounded independent scalar trace/matching benchmark.

Uses Dirac completeness/traces rather than the evaluator's explicit spinor sum.
This is a kinematic/algebraic check, not an independent nuclear response model.
"""
from pathlib import Path
import argparse
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_space import GAMMA,G5,METRIC
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.physics import MN_GEV
from dm_discovery.spin_zero import ScalarCandidate,ScalarBlock,scalar_matching_audit,project_scalar
from dm_discovery.search import source_fingerprint
from dm_discovery.f_nuclear import write

ROOT=Path(__file__).resolve().parents[1]

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    write(out/'protocol.json',dict(trace_tolerance=1e-8,scaled_NR_tolerance=1e-4,
        physical_NR_tolerance=.10,S_wave_reference_tolerance=1e-5,
        masses_GeV=[500,1500,5000],deltas_keV=[-100,0,360],kinetics_GeV=[.001,.1],angles=[-.81,.13,.93]))
    slash=lambda p:np.einsum('m,mij->ij',METRIC*p,GAMMA)
    rows=[];matching=[]
    for m in (500.,1500.,5000.):
        for delta in (-100.,0.,360.):
            for label in 'SPVA':
                c=ScalarCandidate(name='independent_trace',mass_GeV=m,delta_keV=delta,blocks=(ScalarBlock(direction=label),))
                matching.append(dict(mass=m,delta=delta,structure=label,scaled=scalar_matching_audit(c,scaled=True),physical=scalar_matching_audit(c)))
                for kinetic in (.001,.1):
                    for z in (-.81,.13,.93):
                        p=TransitionPoint(m_chi=m,m_chi_out=m+delta*1e-6,m_target=MN_GEV,sqrt_s=max(m,m+delta*1e-6)+MN_GEV+kinetic,cos_theta=z)
                        v=p.vectors();mass_sum=p.m_chi+p.m_chi_out
                        g=[mass_sum*np.eye(4),mass_sum*1j*G5,slash(v[0]+v[2]),slash(v[0]+v[2])@G5]['SPVA'.index(label)]
                        bar=GAMMA[0]@g.conj().T@GAMMA[0]
                        ref=float(np.trace((slash(v[3])+MN_GEV*np.eye(4))@g@(slash(v[1])+MN_GEV*np.eye(4))@bar).real/2*c.coefficient_GeV_minus2**2)
                        got=float(np.sum(abs(c.matrix(p))**2)/2);err=abs(got/ref-1)
                        rows.append(dict(mass=m,delta=delta,structure=label,kinetic=kinetic,cos_theta=z,trace_reference=ref,spin_sum=got,relative_error=err,passed=err<1e-8))
    m=1000.;p=.001;w=np.hypot(m,p)+np.hypot(MN_GEV,p)
    c=ScalarCandidate(name='S_wave',mass_GeV=m,blocks=(ScalarBlock(direction='S'),))
    partial,beta=project_scalar(c.matrix,m,m,MN_GEV,w,order=64)
    got=float(max(np.linalg.svd(a,compute_uv=False)[0] for a in partial))
    expected=beta*4*m*MN_GEV*c.coefficient_GeV_minus2/(16*np.pi)
    wave_error=abs(got/expected-1)
    passed=all(r['passed'] for r in rows) and wave_error<1e-5
    write(out/'trace_points.json',rows);write(out/'matching_points.json',matching)
    summary=dict(status='passed' if passed else 'failed',trace_points=len(rows),max_trace_error=max(r['relative_error'] for r in rows),
        max_scaled_matching_error=max(r['scaled']['maximum_relative_error'] for r in matching),
        max_physical_NR_error=max(r['physical']['maximum_relative_error'] for r in matching),S_wave_relative_error=wave_error,
        source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',
        evidence='Dirac traces vs explicit spinors; free nucleon NR expansion; low momentum partial-wave normalization; no nuclear-many-body validation')
    write(out/'summary.json',summary);print(summary)
    if not passed:raise ArithmeticError('Independent scalar benchmark failed')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args();run(a.output)
