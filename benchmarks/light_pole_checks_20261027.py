"""Independent low-J Weyl/Born integration and finite-domain light-pole checks.

No fit, API, or changing data. Integration uses a logarithmic angular variable;
Wigner matrices use a spin-generator exponential, neither production recurrence.
Tolerances are declared here before running. Born matrices use separate Weyl
spinors; helicity state rotations and kinematics retain the stated conventions.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import argparse,json,math,time
import numpy as np
from scipy.linalg import expm
from scipy.integrate import quad_vec
from benchmarks.three_spin_pole_checks_20261027 import control,born
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.physics import MN_GEV
from dm_discovery.pole_partials import (angular_contract,numerator_components,project_components,
    resolved_point,reconstruct,VERSION)
from dm_discovery.unitarity_gate import UnitarityPolicy,audit,enforce,GateFailure
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]
PROJECTION_RTOL=2e-9


def generator_wigner(J,mu,z):
    """d(row=initial mu,col=final mu) from exp(-i theta Jy)."""
    ms=np.arange(J,-J-1,-1);up=np.zeros((len(ms),len(ms)))
    for j,m in enumerate(ms):
        if j:up[j-1,j]=np.sqrt((J-m)*(J+m+1))
    d=expm(-np.arccos(z)*(up-up.T)/2)
    return np.array([[d[int(round(J-mi)),int(round(J-mf))] if abs(mi)<=J and abs(mf)<=J else 0.
        for mi in mu] for mf in mu])


def independent_partial(point,parameters,family,n,J):
    mu,rotate,_=angular_contract(family);B=2*point.momentum*point.momentum_out
    d=min(e.mass_GeV**2-point.model_copy(update={'cos_theta':1.}).t for e in parameters.poles)
    def integrand(u):
        z=float(np.clip(1-d/B*np.expm1(u),-1,1))  # integration endpoint roundoff only
        p=point.model_copy(update={'cos_theta':z})
        return generator_wigner(J,mu,z)*rotate(born(p,parameters,family,n),np.arccos(z))*(d/B*np.exp(u))
    beta=np.sqrt(2*point.momentum/point.sqrt_s*2*point.momentum_out/point.sqrt_s)
    # Absolute tolerance scales with the physical amplitude, never a unit-size
    # tolerance that would accept the tiny coupling benchmark without work.
    scale=max(np.linalg.norm(integrand(.5*np.log1p(2*B/d))),1e-300)
    value,error=quad_vec(integrand,0.,np.log1p(2*B/d),epsabs=scale*2e-12,epsrel=2e-12,limit=1200)
    return beta/(32*np.pi)*value,float(error/scale)


def check(output):
    output.mkdir(parents=True,exist_ok=False);projection=[];resolved=[];hard=[];t=time.monotonic()
    policy=UnitarityPolicy()
    for family in ('scalar','fermion','vector'):
        for delta in (0.,300.,-300.):
            for mass in (.01,.1,1.,10.):
                item,p=control(family,'CP',mass,delta=delta,count=2);card=item.card()
                # Different pole masses check a coherent sum, not duplicate denominators.
                p=p.model_copy(update={'poles':(p.poles[0],p.poles[1].model_copy(update={'mass_GeV':mass*1.7}))})
                ex=list(card.exchanges);ex[1]=ex[1].model_copy(update={'mass_GeV':mass*1.7});card=card.model_copy(update={'exchanges':tuple(ex)})
                row=resolved_point(card,family,'proton',.5,policy)
                resolved.append(dict(family=family,delta_keV=delta,mediator_GeV=mass,**row))
                if mass in (.01,1.) and delta in (0.,300.):
                    point=TransitionPoint(m_chi=card.mass_GeV,m_chi_out=card.mass_GeV+card.delta_keV*1e-6,
                        m_target=MN_GEV,sqrt_s=max(card.mass_GeV,card.mass_GeV+card.delta_keV*1e-6)+MN_GEV+.5,cos_theta=0.)
                    parts=numerator_components(card,family,'proton',point)
                    aa,beta,js,_,_=project_components(parts,point,family,8.5 if family!='fermion' else 8.,2)
                    for J in ([0.,2.] if family=='fermion' else [.5,2.5]):
                        ref,quad=independent_partial(point,p,family,'proton',J);got=aa[np.where(js==J)[0][0]]
                        error=float(np.linalg.norm(got-ref)/max(np.linalg.norm(ref),1e-300))
                        projection.append(dict(family=family,delta_keV=delta,mediator_GeV=mass,J=J,error=error,
                            reference_quadrature_error=quad,tolerance=PROJECTION_RTOL,passed=error<PROJECTION_RTOL))
            # Full original energy/channel policy; no angular/energy relaxation.
            card=control(family,'P',.01,delta=delta)[0].card();wave=audit(card,family,policy)
            accepted=enforce(wave,.499/wave['largest'])
            try:enforce(wave,.501/wave['largest'])
            except GateFailure as exc:rejected=exc.status=='physical_rejection' and exc.feedback['code']=='partial_wave_bound'
            else:rejected=False
            hard.append(dict(family=family,delta_keV=delta,points=len(wave['points']),policy_hash=wave['policy_hash'],
                accepted_norm=accepted['measured_norm'],rejected_0501=rejected,passed=rejected and accepted['measured_norm']<.5,
                largest=wave['largest'],maxJ=max(r['Jmax'] for r in wave['points'])))
            print(family,delta,'complete',flush=True)
    summary=dict(status='passed' if all(r['passed'] for r in projection+hard) else 'failed',
        source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,method=VERSION,
        projection=projection,resolved=resolved,hard_gate=hard,seconds=time.monotonic()-t,
        max_projection_error=max(r['error'] for r in projection),max_reconstruction_error=max(r['reconstruction'] for r in resolved),
        policy=policy.model_dump(mode='json'),inference_tier='synthetic_test',global_pvalue=None,api_calls=0,
        scope='Independent Weyl-Born low-J integration; exact registered scalar t-poles, finite energy/channel domain; no independent nuclear/detector validation')
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('resolved','projection','hard_gate')},indent=2))
    if summary['status']!='passed':raise SystemExit(1)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);check(p.parse_args().output)
