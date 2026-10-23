"""Constructive scalar self-energy from two declared distinguishable states.

Only order g_chi*g_N*kappa^2 is included. Pi_R(0)=Pi_R'(0)=0; no Dyson
resummation, arbitrary logarithm, unspecified counterterm, vertex or box claim.
"""
from functools import lru_cache
import numpy as np
from scipy.integrate import quad
from pydantic import Field
from .schemas import Strict


@lru_cache(maxsize=50000)
def pair_bubble_subtracted(z,m1,m2):
    if z==0:return 0j
    threshold=(m1+m2)**2
    def integrand(x):
        r=z*x*(1-x)/(m1*m1*x+m2*m2*(1-x))
        if abs(r)<.03:return sum(r**k/k for k in range(2,13))
        return (-np.log1p(-r) if r<1 else -np.log(r-1))-r
    points=None;imag=0.
    if z>threshold:
        lam=(z-(m1+m2)**2)*(z-(m1-m2)**2);beta=np.sqrt(lam)/z
        center=(z-m1*m1+m2*m2)/(2*z);points=[center-beta/2,center+beta/2];imag=np.pi*beta
    elif z==threshold:points=[m2/(m1+m2)]
    # Pi_R starts at z^2. An absolute 1e-12 tolerance can accept an
    # under-resolved endpoint for hierarchical masses when Pi_R is tiny.
    # The spacelike integrand is positive: require relative convergence there.
    # Timelike real parts can cross zero, so retain an explicit absolute floor.
    absolute=0. if z<0 else 1e-12
    result=quad(integrand,0.,1.,epsabs=absolute,epsrel=2e-10,
                points=points,limit=200,full_output=1)
    real,error=result[:2]
    if len(result)>3 or not np.isfinite([real,error]).all() or error>max(absolute,2e-10*abs(real)):
        raise ArithmeticError('Scalar-pair self-energy quadrature unresolved')
    return complex(real,imag)


class ScalarPairSelfEnergy(Strict):
    mediator_GeV: float=Field(gt=0)
    intermediate_GeV: float=Field(gt=0)
    second_intermediate_GeV: float=Field(gt=0)
    kappa_GeV: float=Field(ge=0)

    @property
    def threshold(self):return (self.intermediate_GeV+self.second_intermediate_GeV)**2
    def self_energy(self,z):
        # No 1/2! for distinguishable X,Y, even when their masses happen to agree.
        return self.kappa_GeV**2/(16*np.pi**2)*pair_bubble_subtracted(float(z),self.intermediate_GeV,self.second_intermediate_GeV)
    def coefficients(self,z):
        d=self.mediator_GeV**2-z
        if d==0:raise ValueError('Physical pole: fixed-order expansion undefined at resonance')
        sigma=self.self_energy(z);ratio=abs(sigma/d)
        if ratio>.1:raise ValueError('Self-energy expansion exceeds the declared perturbative domain')
        return dict(tree=1/d,one_loop=sigma/d**2,total=1/d+sigma/d**2,perturbative_ratio=float(ratio),retained_order='g_chi*g_N*kappa^2')
    def cut_check(self,z):
        m1,m2=self.intermediate_GeV,self.second_intermediate_GeV
        beta=np.sqrt((1-(m1+m2)**2/z)*(1-(m1-m2)**2/z)) if z>self.threshold else 0.
        return dict(twice_imaginary_self_energy=float(2*self.self_energy(z).imag),phase_space_cut=float(self.kappa_GeV**2*beta/(8*np.pi)),
                    intermediate_states='X Y, distinguishable real scalars',threshold_GeV2=self.threshold,subtraction='value and slope at zero')
    def spacelike_dispersion(self,z):
        if z>0:raise ValueError('Independent dispersion check restricted to spacelike/zero z')
        T=self.threshold;m1,m2=self.intermediate_GeV,self.second_intermediate_GeV
        def f(r):
            beta=np.sqrt((1-r)*(1-(m1-m2)**2/T*r))
            return r*beta/(1-z*r/T)
        return z*z*self.kappa_GeV**2/(16*np.pi**2*T*T)*quad(f,0.,1.,epsabs=1e-12,epsrel=1e-11)[0]


def tree_card(card):
    replacements=[]
    for e in card.exchanges:
        if e.kind in ('scalar_self_energy','scalar_pair_self_energy'):
            d=e.model_dump();d.update(kind='scalar',intermediate_GeV=None,second_intermediate_GeV=None,kappa_GeV=None)
            replacements.append(type(e).model_validate(d))
        else:replacements.append(e)
    return card.model_copy(update={'exchanges':tuple(replacements)})


def has_loop(card):return any(e.kind in ('scalar_self_energy','scalar_pair_self_energy') for e in card.exchanges)


def loop_checks(card):
    checks=[]
    for e in card.exchanges:
        if e.kind not in ('scalar_self_energy','scalar_pair_self_energy'):continue
        loop=e.loop_model();T=(e.intermediate_GeV+(e.second_intermediate_GeV or e.intermediate_GeV))**2
        for z in (0.,.8*T,1.2*T,3*T):
            check=loop.cut_check(z)
            if not np.isclose(check['twice_imaginary_self_energy'],check['phase_space_cut'],rtol=1e-10,atol=1e-12):raise ValueError('Declared loop cut failed')
            checks.append(check)
    return checks
