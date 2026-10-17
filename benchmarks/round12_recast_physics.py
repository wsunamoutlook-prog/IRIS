"""Independent implementation of the LO Helm/SHM recast rate and integration.

No detector or nuclear-many-body validation: reference uses the same declared
Helm shape and NIST inputs, but separate sin/cos, velocity quadrature, units and
adaptive integration, not the rate function to generate its reference answer.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math

import numpy as np
from scipy.integrate import quad

from dm_discovery.lz_recast import (RECAST_VERSION, GF_GEV_MINUS2, Z_RATIO,
    EventAssumptions, OneAttributedSignal, energy_grid, o1_research_rate)
from dm_discovery.physics import XE_A, XE_ATOMIC_U, XE_ATOM_FRACTIONS
from dm_discovery.schemas import Halo, digest
from dm_discovery.search import source_fingerprint

ROOT=Path(__file__).resolve().parents[1]
TOL=dict(rate_relative=2e-7,rate_absolute=1e-24,count_relative=.003,
         intensity_relative=.003,integration_absolute=1e-25)


def independent_eta(vcut,halo):
    v0=halo.v0_kms/299792.458;ve=halo.vlab_kms/299792.458;vesc=halo.vesc_kms/299792.458
    if vcut>=vesc+ve:return 0.
    z=vesc/v0;norm=math.erf(z)-2*z*math.exp(-z*z)/math.sqrt(math.pi)
    def radial(u):
        low=max(abs(u-ve),vcut);high=u+ve
        if low>=high:return 0.
        return u*math.exp(-(u/v0)**2)*(high-low)
    points=sorted(set(p for p in [ve,abs(vcut-ve),vcut+ve] if 0<p<vesc))
    integral=quad(radial,0,vesc,points=points,epsabs=1e-24,epsrel=1e-11)[0]
    return 2*math.pi*integral/(norm*math.pi**1.5*v0**3*ve)


def reference_rate(e,mass,delta,cp,cn,halo):
    rate=0.
    mean_atomic=float(np.dot(XE_ATOM_FRACTIONS,XE_ATOMIC_U))
    # Work with atom fractions and targets per kg of the isotope mixture,
    # independently of the production kernel's isotope mass-fraction sum.
    target_number=1/(mean_atomic*.93149410242*1.7826619216279e-27)
    for a,atomic,number_fraction in zip(XE_A,XE_ATOMIC_U,XE_ATOM_FRACTIONS):
        ma=atomic*.93149410242-54*.00051099895
        mu=mass*ma/(mass+ma)
        er=e*1e-6
        velocity=(ma*er/mu+delta*1e-6)/math.sqrt(2*ma*er)
        invspeed=independent_eta(velocity,halo)
        if invspeed==0:continue
        q=math.sqrt(2*ma*er)
        c=1.23*float(a)**(1/3)-.6;s=.9
        r=math.sqrt(c*c+7*math.pi**2*.52**2/3-5*s*s)
        x=q*r/.1973269804
        shape=(3*(math.sin(x)-x*math.cos(x))/x**3)**2*math.exp(-(q*s/.1973269804)**2)
        differential_prefactor=ma*(54*cp+(a-54)*cn)**2/(2*math.pi)*shape
        rate+=number_fraction*target_number*halo.rho_GeV_cm3/mass*29979245800.*86400.*.3893793721e-27*1e-6*differential_prefactor*invspeed
    return float(rate)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    def save(name,obj):(out/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
    save('predeclared_tolerances.json',TOL)
    cases=[('elastic_isoscalar',100.,0.,1e-7,1e-7),
           ('fixed_higgsino_endo',1080.,325.,Z_RATIO*GF_GEV_MINUS2/math.sqrt(2),GF_GEV_MINUS2/math.sqrt(2)),
           ('heavy_endo_Z_ratio',10000.,400.,Z_RATIO*1e-7,1e-7)]
    rows=[];integrals=[]
    energies=np.array([5.4,38.,100.,248.,400.])
    for name,m,d,cp,cn in cases:
        for ve in [232.,276.]:
            halo=Halo(vlab_kms=ve)
            actual=o1_research_rate(energies,m,d,cp,cn,halo)
            for e,a in zip(energies,actual):
                ref=reference_rate(e,m,d,cp,cn,halo);err=abs(a-ref)
                rows.append(dict(model=name,vlab_kms=ve,energy_keV=float(e),actual=float(a),reference=ref,
                    absolute_error=float(err),relative_error=float(err/abs(ref)) if ref else None,
                    passed=bool(err<=TOL['rate_absolute']+TOL['rate_relative']*abs(ref))))
            # Numerically independent adaptive energy integral of the scalar reference.
            sigma=math.sqrt(23**2+23**2);acceptance=.5;factor=2.84*365.25*1000*acceptance
            def integrand(e,kind):
                if kind=='count':
                    probability=.5*(math.erfc((e-269.9)/(sigma*math.sqrt(2)))
                                     -math.erfc((e-5.4)/(sigma*math.sqrt(2))))
                else:
                    probability=math.exp(-.5*((248-e)/sigma)**2)/(sigma*math.sqrt(2*math.pi))
                return factor*reference_rate(e,m,d,cp,cn,halo)*probability
            # Split at fixed 10-keV intervals plus exact isotope kinematic edges;
            # this resolves the narrow support near the halo cutoff.
            breaks=list(np.arange(1e-8,800.,10.))+[800.]
            vmax=(544+ve)/299792.458
            for atom in XE_ATOMIC_U:
                ma=atom*.93149410242-54*.00051099895;mu=m*ma/(m+ma)
                rad=1-2*d*1e-6/(mu*vmax*vmax)
                if rad>=0:
                    for sign in [-1,1]:
                        edge=mu*mu*vmax*vmax/(2*ma)*(1+sign*math.sqrt(rad))**2*1e6
                        if 0<edge<800:breaks.append(edge)
            breaks=sorted(set(breaks))
            # Above800 the Gaussian factor is below1e-59; no discarded sizable ROI contribution.
            refs=[sum(quad(lambda e:integrand(e,k),a,b,epsabs=1e-25,epsrel=1e-7,limit=100)[0]
                      for a,b in zip(breaks[:-1],breaks[1:])) for k in ['count','intensity']]
            grid=energy_grid(.25);rate=o1_research_rate(grid,m,d,cp,cn,halo)
            values=OneAttributedSignal(EventAssumptions()).moments(grid,rate,sigma,acceptance)
            for k,a,ref in zip(['count','intensity'],values,refs):
                error=abs(a-ref)
                integrals.append(dict(model=name,vlab_kms=ve,quantity=k,actual=a,reference=ref,
                    relative_error=error/abs(ref) if ref else None,
                    passed=error<=TOL['integration_absolute']+TOL[k+'_relative']*abs(ref)))
    for name,table in [('rates.csv',rows),('integrals.csv',integrals)]:
        with (out/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=table[0]);w.writeheader();w.writerows(table)
    summary=dict(status='passed' if all(r['passed'] for r in rows+integrals) else 'failed',
        inference_tier='synthetic_test',evaluator_version=RECAST_VERSION,source_hash=source_fingerprint(ROOT),
        dataset_hash=digest(dict(cases=cases,tolerances=TOL,energies=energies.tolist(),velocities=[232,276])),
        reference_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        rate_comparisons=len(rows),integral_comparisons=len(integrals),
        max_rate_relative_error=max(r['relative_error'] or 0 for r in rows),
        max_integral_relative_error=max(r['relative_error'] or 0 for r in integrals),
        reference='Independent trigonometric Helm, Galactic radial/angular velocity quadrature, atom-fraction normalization, adaptive energy integration',
        limitations='Same Helm/SHM/NIST assumptions; no experimental detector validation or nuclear many-body accuracy claim',
        global_pvalue=None)
    save('summary.json',summary);print(json.dumps(summary,indent=2))
    return 0 if summary['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
