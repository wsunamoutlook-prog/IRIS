"""Independent SI cross-section/velocity integral, never used for search scoring.

Fan--Reece v3 Eqs. 6--7; optional normalized common nuclear form factor from
Vietze et al. 1412.6091v2 Table II. Copies mass/abundance conventions as inputs,
but does not call production matching, halo, form-factor or rate code for the
independent prediction. Production functions are called only for comparison.
"""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import argparse
import hashlib
import json
import math
import time
from pathlib import Path
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.known_models import higgsino_transition
from dm_discovery.spin_comparison import SharedForward
from dm_discovery.f_nuclear import recoil_rate

C=299792.458
GF=1.1663787e-5
MN=.93891875434
GEV2CM2=.3893793721e-27
HBARC=.1973269804
MASS=1100.
DELTA=350.
MU=MASS*MN/(MASS+MN)
SIGMA=MU**2*(GF/math.sqrt(2))**2/math.pi*GEV2CM2
RATIO=-(1-4*.23122)
EXPOSURE=220*4710
A=np.array([124,126,128,129,130,131,132,134,136])
U=np.array([123.9058920,125.9042983,127.9035310,128.9047808611,
            129.903509349,130.90508406,131.9041550856,133.90539466,135.907214484])
FRACTIONS=np.array([.000952,.000890,.019102,.264006,.040710,.212324,.269086,.104357,.088573])
TARGET_MASS=U*.93149410242-54*.00051099895
TARGET_COUNT=FRACTIONS/(np.dot(FRACTIONS,U)*.93149410242*1.7826619216279e-27)
# Published b and c1..c5, no fit to Higgsino/event results. Xe131 has L=2 too.
VIETZE={
 128:(2.2827,[-126.477,35.8755,-3.71573,.138943,-.00188269]),
 129:(2.2853,[-128.119,36.5224,-3.8279,.152667,-.00287012]),
 130:(2.2879,[-129.762,37.2824,-3.94541,.158662,-.00288539]),
 131:(2.2905,[-131.284,37.9093,-4.05914,.172425,-.00386294]),
 132:(2.2930,[-132.841,38.4859,-4.08455,.153298,-.0013897]),
 134:(2.2981,[-135.861,39.6999,-4.2619,.163642,-.00164356]),
 136:(2.3031,[-138.793,40.9232,-4.43581,.169986,-.00148137]),
}
D131=[2.17510,-1.25401,.214780,-.0111863,9.21915e-5]


def eta_independent(vm,vesc,ve=232.,order=64):
    """Positive quadrature of shifted, truncated Maxwell speed density / v.

    All velocities km/s; result (km/s)^-1. Integrate the angular Gaussian
    analytically, then speed numerically, splitting at vesc-ve.
    """
    v0=220.;z=vesc/v0
    norm=math.erf(z)-2*z*math.exp(-z*z)/math.sqrt(math.pi)
    nodes,weights=np.polynomial.legendre.leggauss(order)
    result=np.zeros_like(vm)
    for low,high in ((0.,vesc-ve),(vesc-ve,vesc+ve)):
        lo=np.maximum(vm,low);ok=lo<high
        v=(high+lo[ok,None])/2+(high-lo[ok,None])*nodes/2
        aa=((v-ve)/v0)**2;bb=(np.minimum(v+ve,vesc)/v0)**2
        # The v in the shifted speed pdf cancels its inverse-speed weight.
        integrand=np.exp(-aa)*(-np.expm1(aa-bb))/(math.sqrt(math.pi)*v0*ve*norm)
        result[ok]+=((high-lo[ok])/2)*(integrand@weights)
    return result


def ff_squared(q,a,kind='helm'):
    if kind=='vietze' and a in VIETZE:
        b,coeff=VIETZE[a];u=(q*b/HBARC)**2/2
        poly=np.polynomial.polynomial.polyval(u,[a,*coeff])
        other=np.polynomial.polynomial.polyval(u,[0.,*D131]) if a==131 else 0.
        return np.exp(-u)*(poly**2+other**2)/a**2
    # For 124,126, the Vietze diagnostic explicitly retains Helm. It is not
    # described as a complete published nine-isotope nuclear calculation.
    skin=.9;radius=math.sqrt((1.23*a**(1/3)-.6)**2+7*math.pi**2*.52**2/3-5*skin**2)
    x=q*radius/HBARC
    ratio=np.ones_like(x)
    nz=x!=0
    ratio[nz]=3*(np.sin(x[nz])-x[nz]*np.cos(x[nz]))/x[nz]**3
    return ratio**2*np.exp(-(q*skin/HBARC)**2)


def independent_rate(e,rho=.3,vesc=544.,kind='helm',propagator=True,order=64):
    pieces=[]
    for a,mt,nt in zip(A,TARGET_MASS,TARGET_COUNT):
        mu=MASS*mt/(MASS+mt);energy=e*1e-6
        q=np.sqrt(2*mt*energy)
        vm=C*(mt*energy/mu+DELTA*1e-6)/q
        eta=eta_independent(vm,vesc,order=order)*C
        form=ff_squared(q,int(a),kind)
        if propagator:form=form/(1+q*q/91.1876**2)**2
        # Paper Eq.7 with v in units of c, sigma in cm² and dE in keV.
        rate=nt*rho/MASS*(C*1e5)*86400*SIGMA*mt/(2*MU**2)*1e-6*(54*RATIO+a-54)**2*form*eta
        pieces.append(rate)
    return np.array(pieces)


def nodes(order=8):
    knots=list(np.arange(1.,701.))+[5.4,215.,269.9,270.]
    for esc in (540.,544.):
        v=(esc+232.)/C
        for mt in TARGET_MASS:
            mu=MASS*mt/(MASS+mt);disc=v*v-2*DELTA*1e-6/mu
            if disc>0:
                for sign in (-1,1):
                    q=mu*(v+sign*math.sqrt(disc));energy=q*q/(2*mt)*1e6
                    if 1.<energy<700.:knots.append(energy)
    knots=np.unique(knots);lo,hi=knots[:-1],knots[1:]
    x,w=np.polynomial.legendre.leggauss(order)
    return ((lo[:,None]+hi[:,None])/2+(hi-lo)[:,None]/2*x).ravel(),((hi-lo)[:,None]/2*w).ravel()


def run(root,out):
    start=time.monotonic();source=source_fingerprint(root)
    validation=json.loads((root/'logs/validation_summary.json').read_text())
    assert validation['status']=='passed' and validation['source_hash']==source
    out.mkdir(parents=True,exist_ok=False)
    forward=SharedForward(root);card=higgsino_transition(mass_GeV=MASS,delta_keV=DELTA)
    _,audit,_=forward(card)
    e,w=nodes();acceptance=np.interp(e,forward.grid,forward.acceptance)
    native=recoil_rate(card,e,forward.bank)
    independent=independent_rate(e).sum(axis=0)
    mask=native>native.max()*1e-8
    maxerr=float(np.max(abs(independent[mask]/native[mask]-1)))
    weightederr=float(w@abs(native-independent)/(w@native))
    checks=dict(spectrum_max_relative_error=maxerr,spectrum_relative_L1=weightederr,
                sigma_neutron_cm2=SIGMA,native_selected_count=audit['reference_selected_count'],
                independent_selected_count=float(EXPOSURE*(w*acceptance)@independent))
    checks['selected_count_relative_error']=abs(checks['independent_selected_count']/checks['native_selected_count']-1)
    report=dict(evaluator_version=EVALUATOR_VERSION,source_hash=source,
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        job_id=os.environ.get('SLURM_JOB_ID'),checks=checks,scenarios=[],
        full_paper_reproduction=False,inference_tier='diagnostic_rate_crosscheck',
        caveats=['No annual-average halo supplied; vlab remains 232 km/s.',
          'Vietze common form factor is a diagnostic based on Table II, including Xe131 L=2; trace Xe124/126 retain Helm.',
          'True-energy integrals are not reconstructed-energy smeared counts.',
          'Acceptance is the existing approximate anchor-based curve, not an independently validated official response.',
          'No likelihood fits, DE, API or toys; live search is unchanged.'])
    for name,rho,esc,kind,prop in [('common',.3,544.,'helm',True),
        ('density_only',.4,544.,'helm',True),('density_and_escape',.4,540.,'helm',True),
        ('nuclear_only',.3,544.,'vietze',True),('density_escape_nuclear',.4,540.,'vietze',True),
        ('paper_contact_limit_partial_inputs',.4,540.,'vietze',False)]:
        piece=independent_rate(e,rho,esc,kind,prop);rate=piece.sum(axis=0)
        row=dict(name=name,rho=rho,vesc=esc,vlab=232.,form_factor=kind,finite_Z_propagator=prop,
                 raw_1_700=float(EXPOSURE*(w@rate)),selected_all=float(EXPOSURE*((w*acceptance)@rate)))
        for low,high,label in ((215.,270.,'215_270'),(5.4,269.9,'5p4_269p9')):
            inside=(e>=low)&(e<=high)
            row['raw_'+label]=float(EXPOSURE*(w[inside]@rate[inside]))
            row['selected_true_'+label]=float(EXPOSURE*((w[inside]*acceptance[inside])@rate[inside]))
        row['trace_isotopes_selected']=float(EXPOSURE*((w*acceptance)@piece[:2].sum(axis=0)))
        report['scenarios'].append(row);print(json.dumps(row),flush=True)
    e2,w2=nodes(16);r2=independent_rate(e2,order=96).sum(axis=0)
    refined=EXPOSURE*((w2*np.interp(e2,forward.grid,forward.acceptance))@r2)
    checks['independent_double_quadrature_relative_error']=float(abs(refined/checks['independent_selected_count']-1))
    # Normalization test for tabulated F² at q=0, including Xe131 L=2 term.
    assert all(abs(ff_squared(np.array([0.]),a,'vietze')[0]-1)<1e-14 for a in A)
    checks['passed']=bool(maxerr<1e-6 and weightederr<1e-7 and checks['selected_count_relative_error']<1e-6
                         and checks['independent_double_quadrature_relative_error']<1e-7)
    report['elapsed_seconds']=time.monotonic()-start
    assert source_fingerprint(root)==source
    (out/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    np.savez_compressed(out/'spectra.npz',energy=e,weights=w,native=native,independent=independent,acceptance=acceptance)
    print(json.dumps(dict(checks=checks,elapsed_seconds=report['elapsed_seconds'])),flush=True)
    if not checks['passed']:raise ArithmeticError('Independent rate crosscheck failed; do not certify closure')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.root,a.out)
