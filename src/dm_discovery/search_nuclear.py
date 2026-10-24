"""Consistent contact response for the live evaluator; frozen detector folding.

Seven GCN isotope densities are used for ALL response channels, including M.
For Xe124/126 (J=0) only the pre-existing Helm M approximation is available.
Their unknown Phi'' and M-Phi contributions are never set to zero: an open
isotope needing them blocks scoring. Exact kinematic closure/zero coefficients
are distinguished from missing data. This is not a full natural-Xe certificate.
"""
from pathlib import Path
import numpy as np
from .complete_nuclear import Bank, SPINS
from .f_nuclear import velocity_moment
from .irreducible_response import response_tensors, standard_coefficients
from .external_o1 import nuclei
from .physics import C_KMS,C_CMS,DAY_SECONDS,GEV2_CM2,KEV_GEV,eta,vmin,helm_squared
from .response_capability import MissingNuclearResponse
from .scalar_search import ScalarForward
from .spin_comparison import energy_knots
from .f_energy import aggregate

VERSION='consistent-gcn-contact-search-1'
BANK_PATH='benchmarks/complete_nuclear_gcn_refined_v1_20261016'


def contract(root):
    bank=Bank(Path(root)/BANK_PATH)
    return dict(version=VERSION,bank_hash=bank.hash,available_isotopes=sorted(bank.W),
        missing_full_densities=[124,126],rare_isotope_M='legacy Helm, J=0 exact spin selection rules',
        missing_response_policy='null score if an open rare isotope requires Phi-double-prime or M-Phi',
        scope='matched contact one-body currents, spins 0/half/one; 1..700 keV',
        exchanges='not certified in this contact policy; use explicit legacy_hybrid in a separate run',
        nuclear_uncertainty_certified=False)


def compiler(card):
    from .scalar_space import ScalarSpace,compile_space as scalar
    from .spin_one import VectorSpace,compile_irreducible
    from .fermion_space import FermionSpace,compile_space as fermion
    from .f_matching import compile_nr
    if isinstance(card,VectorSpace):return compile_irreducible(card),1.
    if isinstance(card,ScalarSpace):fn=scalar(card);spin=0.
    else:fn=(fermion(card) if isinstance(card,FermionSpace) else compile_nr(card))[0];spin=.5
    return lambda t:standard_coefficients(fn(t)),spin


def isotope_closed(card,ma):
    v=(card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS;m=card.mass_GeV
    gm=v*v/(np.sqrt(1-v*v)*(1+np.sqrt(1-v*v)))
    exact=2*m*ma*gm/(np.sqrt((m+ma)**2+2*m*ma*gm)+m+ma)*1e6
    nr=.5*m*ma/(m+ma)*v*v*1e6
    return card.delta_keV>max(exact,nr)


def isotope_response(card,iso,e,currents,spin,bank):
    A=iso['A'];ma=iso['nuclear_mass_GeV'];q=np.sqrt(2*ma*e*KEV_GEV)
    r0,r1=response_tensors(currents,q,spin);J=SPINS.get(A,0.)
    if A in bank.W:
        W=bank.tables(A,e)
    else:
        if A not in (124,126):
            raise MissingNuclearResponse('Undeclared missing xenon density',isotopes=[A])
        # J=0 allows M and Phi'', including their interference; the other
        # multipoles vanish by angular-momentum/parity selection rules.
        # Do not use a small-number threshold to hide a missing response.
        # Inspect unsquared currents so underflow cannot hide an unknown term.
        # Correlated cancellation of P_{s,s-1}-Q P_{s,s+1} would require an
        # exact symbolic certificate; zero floating samples are not one.
        needs_phi=any(k[0]=='P' and k[2]!=k[1] and np.any(v)
                      for k,v in currents.items())
        if needs_phi:
            raise MissingNuclearResponse(f'Open Xe{A} lacks Phi-double-prime/M-Phi density',
                isotopes=[A],responses=['Phi_double_prime','M_Phi_double_prime'],
                currents=[list(k) for k,v in currents.items() if np.any(v)],
                bank_hash=bank.hash,energy_keV=[float(e.min()),float(e.max())])
        W=np.zeros_like(r0);charge=np.array([A,108-A])
        W[:,0]=helm_squared(q,A)[:,None,None]*np.outer(charge,charge)/(16*np.pi)
    norm=4*np.pi/(2*J+1)
    a0,a1=(norm*np.sum(r*W,axis=(1,2,3)) for r in (r0,r1))
    if np.any(a0<0) or np.any(a1<0) or not np.isfinite(a0+a1).all():
        raise ArithmeticError('Negative/nonfinite consistent response; no clipping/PSD repair')
    return a0,a1


def rate(card,energy,bank,return_audit=False):
    if card.exchanges:raise NotImplementedError('Consistent contact backend does not certify pole/loop matching')
    e=np.asarray(energy,float)
    if e.ndim!=1 or not len(e) or not np.isfinite(e).all() or np.any(e<1) or np.any(e>700):
        raise MissingNuclearResponse('No nuclear response extrapolation outside 1..700 keV',energy_domain_keV=[1,700])
    fn,spin=compiler(card);out=np.zeros_like(e);states=[];active=set()
    for iso in nuclei('Xe'):
        A=iso['A'];ma=iso['nuclear_mass_GeV'];closed=isotope_closed(card,ma)
        states.append(dict(A=A,closed=bool(closed),response='GCN' if A in bank.W else 'Helm_M_only'))
        if closed:continue
        q=np.sqrt(2*ma*e*KEV_GEV);c=fn(-q*q)
        active.update(k for k,v in c.items() if np.any(v))
        a0,a1=isotope_response(card,iso,e,c,spin,bank)
        vm=vmin(e,card.mass_GeV,ma,card.delta_keV)
        out+=iso['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*ma/(2*np.pi)*(a0*eta(vm,card.halo)+a1*velocity_moment(vm,card.halo))
    if np.any(out<0) or not np.isfinite(out).all():raise ArithmeticError('Invalid consistent contact spectrum')
    audit=dict(version=VERSION,nuclear_bank_hash=bank.hash,spin_DM=spin,isotopes=states,
        irreducible_currents=sorted(active),physical_nuclear_error_certified=False,
        assumptions=['matched leading one-body currents','consistent GCN M and interference for seven isotopes',
                     'Xe124/126 Helm M only; nonzero missing responses block scoring','1..700 keV; no high-q error certification'])
    from .incoming_population import apply_population
    out=apply_population(card,out,audit)
    return (out,audit) if return_audit else out


class ContactForward(ScalarForward):
    """Same detector tensors; use all nuclear knots in convergence quadrature."""
    def _weights(self,card):
        knots=np.unique(np.r_[energy_knots(card,self.grid),self.bank.energy])
        lo,hi=knots[:-1],knots[1:];old=None;history=[]
        for order in (4,8,16):
            z,w=np.polynomial.legendre.leggauss(order)
            e=((hi+lo)[:,None]/2+(hi-lo)[:,None]/2*z).ravel()
            wt=((hi-lo)[:,None]/2*np.broadcast_to(w,(len(lo),order))).ravel()
            r,audit=rate(card,e,self.bank,True);out=aggregate(self.grid,e,wt,r)
            norm=float(out@self.acceptance)
            if norm<=0:raise NotImplementedError('No accepted contact signal in declared response domain')
            err=None if old is None else float(abs(out-old)@self.acceptance/norm)
            history.append(dict(order=order,relative_l1=err))
            if err is not None and err<1e-5:
                audit['quadrature']=dict(history=history,tolerance=1e-5)
                return out,audit
            old=out
        raise ArithmeticError('Consistent contact quadrature unresolved')
    rate_function=staticmethod(rate)


class DispatchForward:
    def __init__(self,legacy,bank):
        self.legacy=legacy
        self.contact=object.__new__(ContactForward)
        self.contact.__dict__.update(legacy.__dict__);self.contact.bank=bank
    def __getattr__(self,name):
        return getattr(self.legacy,name)
    def __call__(self,card,**kwargs):
        if card.exchanges:
            raise MissingNuclearResponse('Pole/loop nuclear integration is not certified under the consistent contact policy',
                required_support='exchange_response_validation',backend=VERSION)
        result=self.contact(card,**kwargs)
        result[1]['nuclear_dispatch']=VERSION
        return result


def install(evaluator):
    if evaluator.config.nuclear_response=='legacy_hybrid':return
    bank=Bank(evaluator.root/BANK_PATH)
    for family,forward in list(evaluator.forwards.items()):
        evaluator.forwards[family]=DispatchForward(forward,bank)
