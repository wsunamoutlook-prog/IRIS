"""Strict, finite CorrelatedF -> existing nuclear evaluator bridge.

Coverage registration is not a claim about the entire F grammar. No matching,
nuclear response, likelihood or unitarity tolerance is changed here. Real
minimal-channel tree models only; every trial still passes the native gates.
"""
from typing import Literal
import numpy as np
from pydantic import model_validator
from .schemas import Strict, Halo
from .physics import MN_GEV
from .incoming_population import IncomingPopulation
from .bootstrap_f import CorrelatedF, CoupledContact, HermitianTwoState, FactorizedScalar
from .f_grammar import FCandidate, FBlock, Expression, Exchange
from .f_matching import term

VERSION = 'correlated-f-nuclear-adapter-1'
REGISTERED = ('SS', 'SP', 'PS', 'PP', 'VV', 'VA', 'AV', 'AA', 'TT')
G_REFERENCE = 1e-8


class UnsupportedAdapter(NotImplementedError):
    def __init__(self, code, reason):
        self.code = code
        super().__init__(reason)


def coverage():
    return dict(version=VERSION, spin=.5, contact_tensors=list(REGISTERED),
        t_powers=[0, 1], s_dependence=False, contact_dimension_max=8,
        pole='factorized scalar t exchange with real S/P vertices', loops=False,
        species='distinguishable Dirac; one elastic or minimal real two-state transition',
        imaginary_transition=False, extra_diagonal_channels=False,
        matching='existing leading NR with per-point full-spin remainder gates',
        all_714_generators=False, full_theory_space=False,
        unitarity='unchanged finite-coupled-tree-1 necessary hard gate')


def _tensor_name(t):
    bare=t.model_copy(update={'s_power':0,'t_power':0})
    for name in REGISTERED:
        if bare == term(name):
            return name
    raise UnsupportedAdapter('unregistered_tensor', 'Tensor is outside registered nuclear adapter; not physically excluded')


def species_coefficient(value, mode):
    return HermitianTwoState(**({'diagonal_1':value} if mode=='elastic' else {'transition_real':value}))


def _coefficient(h, mode):
    if h.transition_imag != 0:
        raise UnsupportedAdapter('complex_transition', 'Complex transition is not registered by this adapter')
    if mode=='elastic':
        if h.diagonal_2 != 0 or h.transition_real != 0:
            raise UnsupportedAdapter('extra_channels', 'Native elastic gate would omit nonzero declared channels')
        return h.diagonal_1
    if h.diagonal_1 != 0 or h.diagonal_2 != 0:
        raise UnsupportedAdapter('extra_channels', 'Native transition gate assumes both diagonal tree blocks vanish')
    return h.transition_real


def polynomial(c0, c1):
    """Native x=-t/ref^2. Keep both declared coordinates, even if initially zero."""
    c=lambda v:Expression(op='constant',value=float(v))
    if c1 == 0:
        return c(c0)
    return Expression(op='add',args=(c(c0),Expression(op='multiply',args=(c(c1),Expression(op='x')))))


class NuclearChannel(Strict):
    construction: CorrelatedF
    mode: Literal['elastic','transition']
    # Retain the original splitting; subtracting two TeV masses loses accuracy.
    delta_keV: float = 0.
    coefficient_GeV_minus2: float = G_REFERENCE

    @model_validator(mode='after')
    def registered(self):
        m=self.construction
        if m.target_mass_GeV != MN_GEV:
            raise UnsupportedAdapter('target_mass', 'Frozen nuclear matching uses its declared common nucleon mass')
        if not 0 < self.coefficient_GeV_minus2 <= 1:
            raise ValueError('Invalid reference coefficient')
        if m.masses_GeV[1] != m.masses_GeV[0]+self.delta_keV*1e-6:
            raise ValueError('Outgoing mass and separately recorded splitting disagree')
        if (self.mode=='elastic') != (self.delta_keV==0):
            raise UnsupportedAdapter('degenerate_transition', 'Degenerate two-species transition needs a different native channel contract')
        if self.mode=='transition' and m.masses_GeV[0]==m.masses_GeV[1]:
            raise ArithmeticError('Nonzero splitting is unresolved in binary64 external masses')
        for c in m.contacts:
            _tensor_name(c.tensor)
            if c.tensor.s_power or c.tensor.t_power not in (0,1):
                raise UnsupportedAdapter('unregistered_dressing', 'Only constant and linear t dressing is registered, not general s matching')
            for n in ('proton','neutron'):
                _coefficient(getattr(c,n),self.mode)
        for p in m.poles:
            if p.pair_cut is not None:
                raise UnsupportedAdapter('loop_not_integrated', 'Correlated loop construction is not certified by this nuclear adapter')
            for h in (p.dark_scalar,p.dark_pseudo):
                _coefficient(h,self.mode)
        return self

    def native(self, name='correlated_f_adapter'):
        self.registered()  # model_copy(update=...) is not a Pydantic validation boundary.
        m=self.construction; groups={}
        for c in m.contacts:
            name_t=_tensor_name(c.tensor)
            row=groups.setdefault(name_t,{n:[0.,0.] for n in ('proton','neutron')})
            power=c.tensor.t_power
            for n in row:
                row[n][power]=((-1)**power*_coefficient(getattr(c,n),self.mode)
                               /(m.reference_GeV**2*self.coefficient_GeV_minus2))
        blocks=tuple(FBlock(contact=term(t),**{n:polynomial(*v) for n,v in row.items()})
                     for t,row in groups.items())
        poles=tuple(Exchange(kind='scalar',mass_GeV=p.mass_GeV,
            chi=tuple(_coefficient(h,self.mode) for h in (p.dark_scalar,p.dark_pseudo)),
            **{n:(getattr(p,n+'_scalar'),getattr(p,n+'_pseudo')) for n in ('proton','neutron')}) for p in m.poles)
        if not blocks and not poles:
            raise UnsupportedAdapter('zero_amplitude', 'Zero amplitude is the null model, not a normalized signal')
        return FCandidate(name=name,mass_GeV=m.masses_GeV[0],delta_keV=self.delta_keV,
            reference_GeV=m.reference_GeV,coefficient_GeV_minus2=self.coefficient_GeV_minus2,
            blocks=blocks,exchanges=poles,max_degree=1)

    def matrix(self, point, nucleon='proton'):
        mi=self.construction.masses_GeV[0]
        if self.mode=='elastic':i=j=0
        elif point.m_chi==mi:i,j=0,1
        else:i,j=1,0
        return self.construction.matrix(point,nucleon,i,j)


def from_native(card):
    """Inverse map for *every* native DE point; no fitted/invented F conversion.

    Exact AST canonicalization groups duplicate polynomial terms. Unregistered
    coordinates/metadata fail closed before any physical or likelihood score.
    """
    if type(card) is not FCandidate or card.species!='Dirac':
        raise UnsupportedAdapter('species', 'Only native distinguishable Dirac cards are registered')
    if card.halo!=Halo() or card.population!=IncomingPopulation():
        raise UnsupportedAdapter('frozen_flux', 'This comparison holds halo and conditional population fixed')
    mode='elastic' if card.delta_keV==0 else 'transition'
    groups={}
    # Fraction arithmetic avoids turning a canonical zero into a scored signal.
    from .polynomial_numerics import exact_polynomial, rounded
    from fractions import Fraction
    for b in card.blocks:
        if b.direction is not None:
            raise UnsupportedAdapter('independent_chart', 'Independent chart functions are the comparison arm, not this correlated subspace')
        t=_tensor_name(b.contact)
        row=groups.setdefault(t,{n:{} for n in ('proton','neutron')})
        for n in row:
            e=getattr(b,n)
            if e.uses_s or e.degree>1:
                raise UnsupportedAdapter('unregistered_dressing', 'General s or higher-degree dressing has not entered this adapter')
            for power,value in exact_polynomial(e):
                if power[1] or power[0]>1:
                    raise UnsupportedAdapter('unregistered_dressing','Outside constant/linear t scope')
                row[n][power[0]]=row[n].get(power[0],Fraction(0))+value
    contacts=[]
    for name,row in groups.items():
        for power in (0,1):
            values={n:rounded(row[n].get(power,Fraction(0))) for n in row}
            if not any(values.values()):continue
            scale=card.reference_GeV**2*card.coefficient_GeV_minus2*(-1)**power
            hs={}
            for n,v in values.items():
                h=v*scale
                if v!=0 and (h==0 or not np.isfinite(h)):
                    raise ArithmeticError('Nonzero adapter coefficient outside binary64 range')
                hs[n]=species_coefficient(h,mode)
            contacts.append(CoupledContact(tensor=term(name).model_copy(update={'t_power':power}),**hs))
    poles=[]
    for p in card.exchanges:
        if p.kind!='scalar':
            raise UnsupportedAdapter('unregistered_exchange','Only tree scalar exchange is registered by this adapter')
        poles.append(FactorizedScalar(mass_GeV=p.mass_GeV,
            dark_scalar=species_coefficient(p.chi[0],mode),dark_pseudo=species_coefficient(p.chi[1],mode),
            **{n+s:v for n in ('proton','neutron') for s,v in zip(('_scalar','_pseudo'),getattr(p,n))}))
    m=CorrelatedF(masses_GeV=(card.mass_GeV,card.mass_GeV+card.delta_keV*1e-6),
        reference_GeV=card.reference_GeV,contacts=tuple(contacts),poles=tuple(poles))
    return NuclearChannel(construction=m,mode=mode,delta_keV=card.delta_keV,
        coefficient_GeV_minus2=card.coefficient_GeV_minus2)


def roundtrip_audit(card):
    """Small spin-resolved identity check before forwarding an admitted point.

    This supplements independent constructor tests; it is not an independent
    nuclear validation. Threshold and all search-region checks stay native.
    """
    from .amplitude_extensions import TransitionPoint
    channel=from_native(card); errors=[]
    ma=card.mass_GeV;mb=ma+card.delta_keV*1e-6
    for i,j in ((0,0),) if not card.delta_keV else ((0,1),(1,0)):
        masses=(ma,mb);w=max(ma,mb)+MN_GEV+.06
        p=TransitionPoint(m_chi=masses[i],m_chi_out=masses[j],m_target=MN_GEV,sqrt_s=w,cos_theta=.23)
        for n in ('proton','neutron'):
            old=card.matrix(p,n);new=channel.construction.matrix(p,n,i,j)
            absolute=float(np.linalg.norm(old-new));norm=float(np.linalg.norm(old))
            if absolute>1e-18+2e-10*norm:
                raise ArithmeticError('Correlated/native full-spin adapter identity unresolved')
            errors.append(dict(incoming=i,outgoing=j,nucleon=n,absolute_error=absolute,reference_norm=norm))
    return dict(status='passed_adapter_identity',version=VERSION,construction_hash=channel.construction.construction_hash,
                checks=errors,scope=coverage())


# The factory is spawn-safe for the existing local parallel DE pool.
from .unified_evaluator import UnifiedEvaluator


class BootstrapNuclearEvaluator(UnifiedEvaluator):
    def __init__(self,root,config,ledger):
        super().__init__(root,config,ledger)
        self.contract=dict(self.contract,bootstrap_adapter=coverage())

    def _evaluate(self,item,card):
        if item.family!='fermion':
            raise UnsupportedAdapter('family','Only the new spin-1/2 adapter is registered')
        check=roundtrip_audit(card)
        return dict(super()._evaluate(item,card),bootstrap_adapter=check)
