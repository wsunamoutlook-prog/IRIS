"""Isoscalar constant-O1 research predictions on external heavy targets.

This is a separate phenomenological Helm/SHM branch. It does not change the
validated low-energy ModelSpec backend or provide detector calibration.
"""
import math
from pathlib import Path
import io
import zipfile
import numpy as np
from scipy.stats import chi2
from .physics import (AMU_GEV, ME_GEV, GEV_KG, GEV2_CM2, KEV_GEV,
                      C_CMS, C_KMS, DAY_SECONDS, eta, helm_squared,
                      vmin, recoil_endpoints, XE_A, XE_ATOMIC_U, XE_ATOM_FRACTIONS)
from .release_inspection import inspect_release

VERSION = 'external-heavy-target-o1-helm-1.0.0'
# NIST atomic masses and natural atom fractions, consulted 2026-09-22.
# https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ele=W (and I,F,Ca,O,C)
ELEMENTS = {
    'W': (74, [(180,179.9467108,.0012),(182,181.94820394,.2650),
               (183,182.95022275,.1431),(184,183.95093092,.3064),(186,185.9543628,.2843)]),
    'I': (53, [(127,126.9044719,1.)]),
    'F': (9, [(19,18.99840316273,1.)]),
    'C': (6, [(12,12.,.9893),(13,13.00335483507,.0107)]),
    'O': (8, [(16,15.99491461957,.99757),(17,16.99913175650,.00038),(18,17.99915961286,.00205)]),
    'Ca': (20, [(40,39.962590863,.96941),(42,41.95861783,.00647),
                (43,42.95876644,.00135),(44,43.95548156,.02086),
                (46,45.9536890,.00004),(48,47.95252276,.00187)]),
    'Xe': (54, list(zip(map(int,XE_A),map(float,XE_ATOMIC_U),map(float,XE_ATOM_FRACTIONS)))),
}
COMPOUNDS = {'Xe': {'Xe':1}, 'CF3I': {'C':1,'F':3,'I':1},
             'C3F8': {'C':3,'F':8}, 'CaWO4': {'Ca':1,'W':1,'O':4}}
CRESST_SHA = '07a3ad4a62132aa29e8d0c31ecc1b5591d515d1eb86955cee65a4053e212cf03'


def nuclei(target):
    if target not in COMPOUNDS: raise ValueError('Unsupported target')
    compound = COMPOUNDS[target]
    formula_mass = sum(count*sum(u*f for _,u,f in ELEMENTS[name][1]) for name,count in compound.items())
    for name,count in compound.items():
        z, isotopes = ELEMENTS[name]
        for a,u,f in isotopes:
            yield dict(element=name,A=a,Z=z,nuclear_mass_GeV=u*AMU_GEV-z*ME_GEV,
                       nuclei_per_kg=count*f/(formula_mass*AMU_GEV*GEV_KG))


def check_model(mass,delta,halo):
    if not all(math.isfinite(x) for x in (mass,delta)) or not 500<=mass<=5000 or not 0<=delta<=400:
        raise ValueError('Research scope: 500..5000 GeV; endothermic delta 0..400 keV')
    if halo.vesc_kms+halo.vlab_kms>850:
        raise ValueError('Research scope: maximum lab speed <=850 km/s')


def support(target,mass,delta,halo):
    check_model(mass,delta,halo)
    rows=[]
    for isotope in nuclei(target):
        limits=recoil_endpoints(mass,isotope['nuclear_mass_GeV'],(halo.vesc_kms+halo.vlab_kms)/C_KMS,delta)
        rows.append(dict(**isotope,energy_interval_keV=None if limits is None else list(map(float,limits))))
    return rows


def rate_by_element(energy,target,mass,delta,coupling,halo):
    check_model(mass,delta,halo)
    e=np.asarray(energy,float)
    if e.ndim!=1 or not np.isfinite(e).all() or np.any(e<=0) or np.any(e>4000) or not math.isfinite(coupling):
        raise ValueError('Finite energies in (0,4000] keV and coupling required')
    result={name:np.zeros_like(e) for name in COMPOUNDS[target]}
    for isotope in nuclei(target):
        ma=isotope['nuclear_mass_GeV']; a=isotope['A']
        q=np.sqrt(2*ma*e*KEV_GEV)
        result[isotope['element']] += (isotope['nuclei_per_kg']*halo.rho_GeV_cm3/mass*C_CMS*DAY_SECONDS
            *GEV2_CM2*KEV_GEV*ma/(2*np.pi)*(a*coupling)**2*helm_squared(q,a)*eta(vmin(e,mass,ma,delta),halo))
    if any(not np.isfinite(v).all() or np.any(v<0) for v in result.values()):
        raise ArithmeticError('Invalid spectrum; never clip')
    return result


def quadrature(target,mass,delta,halo,order=16,extra=()):
    intervals=[r['energy_interval_keV'] for r in support(target,mass,delta,halo) if r['energy_interval_keV'] is not None]
    if not intervals: return np.array([],float),np.array([],float)
    high=max(r[1] for r in intervals)
    breaks=sorted(set([0.,high]+list(np.arange(10.,high,10.))+
                      [x for r in intervals for x in r if 0<x<high]+[float(x) for x in extra if 0<x<high]))
    nodes,weights=np.polynomial.legendre.leggauss(order)
    lo,hi=np.array(breaks[:-1]),np.array(breaks[1:])
    return (((lo+hi)[:,None]+(hi-lo)[:,None]*nodes)/2).ravel(),((hi-lo)[:,None]*weights/2).ravel()


def load_cresst(archive):
    inventory=inspect_release(archive)
    if inventory['archive_sha256']!=CRESST_SHA: raise ValueError('Unreviewed CRESST archive')
    result={}
    with zipfile.ZipFile(archive) as z:
        for detector,exposure,threshold,sigma in [('TUM40',29.35,.603,.090),('Lise',52.15,.307,.062)]:
            events=np.loadtxt(io.BytesIO(z.read(f'Files/{detector}_AR.dat')))
            if events.ndim!=1 or not np.isfinite(events).all() or np.any(events<threshold) or np.any(events>40):
                raise ValueError('Changed CRESST event domain')
            efficiencies={}
            for element in ['O','Ca','W']:
                table=np.loadtxt(io.BytesIO(z.read(f'Files/{detector}_eff_AR_{element}.dat')))
                if table.shape!=(10000,2) or not np.isfinite(table).all() or np.any(np.diff(table[:,0])<=0) or np.any(table[:,1]<0) or np.any(table[:,1]>1):
                    raise ValueError('Invalid CRESST acceptance')
                efficiencies[element]=table
            result[detector]=dict(events=events,efficiencies=efficiencies,exposure_kg_day=exposure,
                                  threshold_keV=threshold,baseline_sigma_keV=sigma)
    return result


def poisson_signal_upper(observed,confidence=.9):
    """Conservative total-signal bound with unknown nonnegative background.

    Invert P(N<=n|s)=1-CL, without background subtraction, for one fixed region.
    Several limits do not constitute a combined 90% interval.
    """
    if type(observed) is not int or observed<0 or not 0<confidence<1:
        raise ValueError('Integer observed count and confidence in (0,1) required')
    return float(chi2.ppf(confidence,2*(observed+1))/2)
