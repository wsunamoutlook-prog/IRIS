"""Finite local spin-half amplitudes with independent complex transition F.

The 714 Lorentz contractions span local four-fermion amplitudes with <=two
explicit momentum factors. They are redundant, not 714 independent theories.
Clifford completeness + metric/epsilon invariant contractions is the spanning
argument; no numerical rank is advertised as a quotient theorem.
"""
import numpy as np
from pydantic import Field,model_validator
from .f_grammar import FCandidate,FBlock,Expression,ONE
from .amplitude_space import contact_generators,project_f,ElasticPoint
from .amplitude_extensions import CHARGE_PARITY
from .f_matching import block_match,transition_block_check,matching_audit
from .f_transitions import inelastic_coefficients
from .physics import MN_GEV
from .on_shell_contacts import reduce_contact
from .amplitude_numerics import coherent_sum

ZERO=Expression(op='constant',value=0.)

class ComplexBlock(FBlock):
    proton_imag: Expression=ZERO
    neutron_imag: Expression=ZERO
    def coupling(self,n,x,y=0.,reverse=False):
        z=getattr(self,n).evaluate(x,y)+1j*getattr(self,n+'_imag').evaluate(x,y)
        return np.conj(z) if reverse else z
    @property
    def derivative_grade(self):
        if self.contact:return len(self.contact.momenta)
        return int(self.direction//4>=2)+int(self.direction%4>=2)
    @property
    def expressions(self):return [getattr(self,n+s) for n in ('proton','neutron') for s in ('','_imag')]


class FermionSpace(FCandidate):
    blocks: tuple[ComplexBlock,...]=Field(default=(),max_length=714)
    max_dimension: int=Field(default=8,ge=6,le=8,strict=True)
    @model_validator(mode='after')
    def local_scope(self):
        if self.exchanges:raise ValueError('This local space excludes poles; retain the existing Exchange grammar separately')
        if any(6+b.derivative_grade+2*e.degree>self.max_dimension for b in self.blocks for e in b.expressions):
            raise ValueError('Local operator dimension budget exceeded')
        if not self.delta_keV and any(e.polynomial() for b in self.blocks for e in (b.proton_imag,b.neutron_imag)):
            raise ValueError('Diagonal elastic local couplings must be real; degenerate off-diagonal species need explicit labels')
        return self
    def factor(self,b):
        if self.species=='Dirac':return 1.
        # Parent schema already restricts diagonal Majorana to regular t-only
        # contacts. In precisely this scope crossing is this exact projector.
        return .5*(1+CHARGE_PARITY[b.contact.left]*(-1)**b.contact.momenta.count('k'))
    def matrix(self,point,nucleon='proton'):
        if nucleon not in ('proton','neutron'):raise ValueError('Unknown nucleon')
        mb=getattr(point,'m_chi_out',point.m_chi);mean=(point.m_chi+mb)/2
        reverse=self.delta_keV*(mb-point.m_chi)<0
        x=-point.t/self.reference_GeV**2;y=(point.s-(mean+point.m_target)**2)/self.reference_GeV**2
        pieces=[]
        for b in self.blocks:
            f=self.factor(b)
            if b.contact:
                ward,reduced,_=reduce_contact(b.contact,point.m_chi,mb,point.m_target,self.reference_GeV)
                f*=ward
                bmat=FBlock(contact=reduced).spin_matrix(point,self.reference_GeV) if f else np.zeros((4,4),complex)
            else:bmat=b.spin_matrix(point,self.reference_GeV)
            pieces.append(self.coefficient_GeV_minus2*f*b.coupling(nucleon,x,y,reverse)*bmat)
        out=coherent_sum(pieces,(4,4))
        if not np.isfinite(out).all():raise ArithmeticError('Nonfinite full spin amplitude')
        return out
    def f_vector(self,point,nucleon='proton'):
        return project_f(self.matrix(point,nucleon),point)
    def complexity(self):
        # Explicit coordinate-dependent description; no basis-invariant count.
        slots=sum(len(e.polynomial()) for b in self.blocks for e in b.expressions)
        return dict(score=slots,coefficient_slots=slots,regular_blocks=len(self.blocks),basis_invariant=False,
                    definition='real polynomial coordinate slots before quotient; not physical parameter rank')


def compile_space(card):
    items=[];reports=[]
    for b in card.blocks:
        if not card.factor(b):continue
        if any(e.uses_s for e in b.expressions):raise NotImplementedError('General s dressing needs intrinsic-velocity nuclear matrix elements')
        # Strip complex coefficient metadata before the existing real spin
        # tensor match. Matching is linear in the full complex coupling.
        ward=1.;steps=[];reduced=b.contact
        if reduced:
            ward,reduced,steps=reduce_contact(reduced,card.mass_GeV,card.mass_GeV+card.delta_keV*1e-6,MN_GEV,card.reference_GeV)
            if not ward:
                reports.append(dict(status='exact_Ward_zero',ward_steps=steps,terms=[]));continue
        bare=FBlock(direction=b.direction,contact=reduced)
        report=block_match(bare,card.mass_GeV,card.reference_GeV)
        if any(t['operator'] in (101,102) or t['v2_power'] for t in report['terms']):
            raise NotImplementedError('Missing higher intrinsic-velocity nuclear currents')
        if card.delta_keV:transition_block_check(bare.model_dump_json(),card.mass_GeV,card.reference_GeV,card.delta_keV)
        items.append((b,report,ward));reports.append(dict(report,ward_steps=steps,ward_factor_real=float(complex(ward).real),ward_factor_imag=float(complex(ward).imag)))
    if not items:raise NotImplementedError('Exactly zero projected amplitude; use the null model, not a normalized signal')
    def coefficients(t):
        t=np.atleast_1d(np.asarray(t,float));out=np.zeros((len(t),15,2),complex);x=-t/card.reference_GeV**2
        for b,report,ward in items:
            coupling=np.array([np.broadcast_to(b.coupling(n,x),x.shape) for n in ('proton','neutron')]).T*card.coefficient_GeV_minus2*ward
            for item in report['terms']:
                out[:,item['operator']-1]+=item['coefficient']*((-t)/MN_GEV**2)[:,None]**item['q2_power']*coupling
        return inelastic_coefficients(out,-t,card.delta_keV*1e-6) if card.delta_keV else out
    return coefficients,reports


def local_slots():
    """All 714 redundant d<=8 contractions, including explicit s,t dressing."""
    return list(contact_generators())


def slot_block(t,mass,reference,delta_keV=0.,nucleon_mass=MN_GEV):
    bare=t.model_copy(update={'s_power':0,'t_power':0,'h':1.})
    if t.s_power:
        e=Expression(op='add',args=(Expression(op='y'),Expression(op='constant',value=((mass+.5*delta_keV*1e-6+nucleon_mass)/reference)**2)))
    elif t.t_power:e=Expression(op='multiply',args=(Expression(op='constant',value=-1.),Expression(op='x')))
    else:e=ONE
    return ComplexBlock(contact=bare,proton=e,neutron=e)
