"""Extensible, data-only F-vector grammar. No Lagrangian or executable strings.

Generic chart directions and correlated regular covariants are equal proposal
interfaces. Polynomial ASTs have finite run budgets, not a fixed template menu.
Poles/cuts enter only through registered on-shell constructions. A new primitive
is unsupported until implemented; it is never silently treated as a contact.
"""
from __future__ import annotations
from typing import Literal
from types import SimpleNamespace
import numpy as np
from pydantic import Field, model_validator
from .incoming_population import IncomingPopulation
from .mass_domain import MASS_MIN_GEV, MASS_MAX_GEV
from .splitting_domain import DELTA_MIN_KEV, DELTA_MAX_KEV
from .schemas import Strict, Halo, digest
from .amplitude_space import ContactTerm, ContactSpec, ElasticPoint, chart, regular_term, ScalarPole
from .analytic_chart import analytic_f
from .amplitude_extensions import VectorPole, ScalarBubbleExchange, majorana_contact_matrix
from .partial_waves import tree_elastic_check
from .amplitude_numerics import coherent_sum

VERSION='correlated-f-grammar-1.2.0'

class Expression(Strict):
    op: Literal['constant','x','y','add','multiply','power']
    value: float | None = None
    power: int | None = Field(default=None,ge=0,le=16,strict=True)
    args: tuple[Expression,...] = ()

    @model_validator(mode='after')
    def valid(self):
        if self.op=='constant':
            if self.value is None or self.power is not None or self.args:raise ValueError('Constant needs only value')
        elif self.op in ('x','y'):
            if self.value is not None or self.power is not None or self.args:raise ValueError('Invariant takes no extra fields')
        elif self.op=='power':
            if self.value is not None or self.power is None or len(self.args)!=1:raise ValueError('Integer power needs one argument')
        elif self.value is not None or self.power is not None or not 2<=len(self.args)<=16:
            raise ValueError('Sum/product needs 2..16 arguments')
        if self.nodes>128 or self.degree>16:raise ValueError('Finite expression budget exceeded')
        return self

    @property
    def nodes(self):return 1+sum(a.nodes for a in self.args)
    @property
    def degree(self):
        if self.op=='constant':return 0
        if self.op in ('x','y'):return 1
        if self.op=='add':return max(a.degree for a in self.args)
        if self.op=='multiply':return sum(a.degree for a in self.args)
        return self.power*self.args[0].degree
    @property
    def uses_s(self):return self.op=='y' or any(a.uses_s for a in self.args)
    def evaluate(self,x,y=0.):
        from .polynomial_numerics import evaluate
        return evaluate(self,x,y)
    def polynomial(self):
        """Round exact canonical IEEE-input coefficients once, rejecting range loss."""
        from .polynomial_numerics import exact_polynomial, rounded
        return {k:rounded(v) for k,v in exact_polynomial(self)}

ONE=Expression(op='constant',value=1.)
class FBlock(Strict):
    direction: int | None = Field(default=None,ge=0,le=15,strict=True)
    contact: ContactTerm | None = None
    proton: Expression=ONE
    neutron: Expression=ONE
    @model_validator(mode='after')
    def valid(self):
        if (self.direction is None)==(self.contact is None):raise ValueError('Exactly one chart direction or regular covariant required')
        if self.contact and (self.contact.h!=1 or self.contact.s_power or self.contact.t_power):
            raise ValueError('All dressing and coupling belongs in F; no hidden contact coefficients')
        return self
    def spin_matrix(self,point,reference):
        if self.direction is not None:return chart(point)[:,self.direction].reshape(4,4)
        return regular_term(self.contact,point)/reference**len(self.contact.momenta)

class Exchange(Strict):
    kind: Literal['scalar','vector','scalar_self_energy','scalar_pair_self_energy']
    mass_GeV: float=Field(gt=0)
    # S/P for scalar, V/A for vector; real Hermitian three-point couplings.
    chi: tuple[float,float]
    proton: tuple[float,float]
    neutron: tuple[float,float]
    intermediate_GeV: float | None=Field(default=None,gt=0)
    second_intermediate_GeV: float | None=Field(default=None,gt=0)
    kappa_GeV: float | None=Field(default=None,ge=0)
    @model_validator(mode='after')
    def valid(self):
        if self.kind in ('scalar_self_energy','scalar_pair_self_energy'):
            if self.intermediate_GeV is None or self.kappa_GeV is None:raise ValueError('Loop states/coupling required')
            if (self.kind=='scalar_pair_self_energy')!=(self.second_intermediate_GeV is not None):raise ValueError('Second mass is required only for the distinguishable pair sector')
        elif self.intermediate_GeV is not None or self.kappa_GeV is not None or self.second_intermediate_GeV is not None:raise ValueError('Unused loop metadata')
        return self
    def pole(self,nucleon):
        a,b=self.chi;c,d=getattr(self,nucleon)
        if self.kind=='vector':return VectorPole(mass_GeV=self.mass_GeV,chi_vector=a,chi_axial=b,target_vector=c,target_axial=d)
        return ScalarPole(mass_GeV=self.mass_GeV,chi_scalar=a,chi_pseudo=b,target_scalar=c,target_pseudo=d)
    def correction(self,t):
        if self.kind not in ('scalar_self_energy','scalar_pair_self_energy'):return 1.
        loop=self.loop_model()
        c=loop.coefficients(float(t))
        return 1+c['one_loop']/c['tree']
    def loop_model(self):
        if self.kind=='scalar_pair_self_energy':
            from .f_loops import ScalarPairSelfEnergy
            return ScalarPairSelfEnergy(mediator_GeV=self.mass_GeV,intermediate_GeV=self.intermediate_GeV,
                    second_intermediate_GeV=self.second_intermediate_GeV,kappa_GeV=self.kappa_GeV)
        if self.kind=='scalar_self_energy':
            return ScalarBubbleExchange(mediator_GeV=self.mass_GeV,intermediate_GeV=self.intermediate_GeV,kappa_GeV=self.kappa_GeV,g_chi=1.,g_target=1.)
        raise ValueError('No loop in this exchange')
    def matrix(self,point,nucleon):return self.pole(nucleon).matrix(point)*self.correction(point.t)

class FCandidate(Strict):
    name: str=Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    mass_GeV: float=Field(default=1000,ge=MASS_MIN_GEV,le=MASS_MAX_GEV)
    delta_keV: float=Field(default=0,ge=DELTA_MIN_KEV,le=DELTA_MAX_KEV)
    species: Literal['Dirac','Majorana','MajoranaTransition']='Dirac'
    reference_GeV: float=Field(default=1.,gt=0)
    coefficient_GeV_minus2: float=Field(default=1e-8,gt=0,le=1.)
    blocks: tuple[FBlock,...]=Field(default=(),max_length=64)
    exchanges: tuple[Exchange,...]=Field(default=(),max_length=8)
    halo: Halo=Halo()
    population: IncomingPopulation=Field(default_factory=IncomingPopulation)
    max_degree: int=Field(default=8,ge=0,le=16,strict=True)
    @model_validator(mode='after')
    def valid(self):
        if self.mass_GeV+self.delta_keV*1e-6 <= 0:raise ValueError('Outgoing mass must be positive')
        if not self.blocks and not self.exchanges:raise ValueError('Empty candidate')
        if any(max(b.proton.degree,b.neutron.degree)>self.max_degree for b in self.blocks):raise ValueError('Run degree budget exceeded')
        if self.species=='Majorana' and (self.delta_keV or self.exchanges or any(b.direction is not None or b.proton.uses_s or b.neutron.uses_s for b in self.blocks)):
            raise ValueError('Majorana currently requires elastic regular covariants with t-only dressing; crossing projection is mandatory')
        if self.species=='MajoranaTransition':
            # Finite off-diagonal C-odd vector sector. Its coefficient is pure
            # imaginary and antisymmetric in the two self-conjugate species.
            # No diagonal-vector Majorana coupling or arbitrary C-even mixture.
            if not self.delta_keV or self.blocks or not self.exchanges:
                raise ValueError('MajoranaTransition requires two distinct nondegenerate states and vector exchanges only')
            if any(e.kind!='vector' or e.chi[1]!=0 for e in self.exchanges):
                raise ValueError('MajoranaTransition currently registers only the off-diagonal dark vector current')
        return self
    @property
    def identity(self):return digest(self.model_dump(mode='json',exclude={'name'}))
    def matrix(self,point,nucleon='proton'):
        if nucleon not in ('proton','neutron'):raise ValueError('Unknown nucleon')
        mean_mass=(point.m_chi+getattr(point,'m_chi_out',point.m_chi))/2
        x=-point.t/self.reference_GeV**2;y=(point.s-(mean_mass+point.m_target)**2)/self.reference_GeV**2
        pieces=[]
        for b in self.blocks:
            if self.species=='Majorana':
                mat=majorana_contact_matrix(ContactSpec(reference_GeV=self.reference_GeV,terms=(b.contact,)),point)*self.reference_GeV**2
            else:mat=b.spin_matrix(point,self.reference_GeV)
            pieces.append(self.coefficient_GeV_minus2*getattr(b,nucleon).evaluate(x,y)*mat)
        phase=1.
        if self.species=='MajoranaTransition':
            difference=getattr(point,'m_chi_out',point.m_chi)-point.m_chi
            if difference==0:raise ValueError('Degenerate transition needs explicit species orientation; diagonal vector forbidden')
            phase=1j*np.sign(difference)
        pieces.extend(phase*e.matrix(point,nucleon) for e in self.exchanges)
        out=coherent_sum(pieces,(4,4))
        if not np.isfinite(out).all():raise ArithmeticError('Nonfinite spin amplitude')
        return out
    def f_vector(self,point,nucleon='proton'):
        # For a pure direct chart proposal use its coefficients, including at
        # singular charts. Regular covariants use the exact analytic inverse.
        if not self.exchanges and all(b.direction is not None for b in self.blocks):
            mean_mass=(point.m_chi+getattr(point,'m_chi_out',point.m_chi))/2
            x=-point.t/self.reference_GeV**2;y=(point.s-(mean_mass+point.m_target)**2)/self.reference_GeV**2
            f=np.zeros(16,complex)
            for b in self.blocks:f[b.direction]+=self.coefficient_GeV_minus2*getattr(b,nucleon).evaluate(x,y)
            return dict(status='direct_chart',F=f,relative_error=0.)
        if isinstance(point,ElasticPoint):return analytic_f(self.matrix(point,nucleon),point)
        from .amplitude_space import project_f
        return project_f(self.matrix(point,nucleon),point)
    def complexity(self):
        # Canonical duplicate block sums; no charge for six correlated AA F's.
        groups={}
        for b in self.blocks:
            key=digest(dict(direction=b.direction,contact=b.contact.model_dump() if b.contact else None))
            g=groups.setdefault(key,{'proton':{},'neutron':{}})
            for n in g:
                from .polynomial_numerics import exact_polynomial
                for k,v in exact_polynomial(getattr(b,n)):g[n][k]=g[n].get(k,0)+v
        groups={k:{n:{a:v for a,v in p.items() if v} for n,p in g.items()} for k,g in groups.items()}
        groups={k:g for k,g in groups.items() if any(g.values())}
        coefficients=sum(len(p) for g in groups.values() for p in g.values())
        powers=sum(sum(k) for g in groups.values() for p in g.values() for k in p)
        score=len(groups)+.5*coefficients+.25*powers+4*len(self.exchanges)+2*sum(e.kind in ('scalar_self_energy','scalar_pair_self_energy') for e in self.exchanges)
        return dict(score=score,regular_blocks=len(groups),coefficient_slots=coefficients,polynomial_degree_sum=powers,
                    exchange_blocks=len(self.exchanges),basis_invariant=False,
                    definition='Canonical polynomial slots in declared regular/chart coordinates; not invariant under arbitrary basis changes')


def candidate_audit(card,*,momenta=(.02,.15,.4)):
    if card.delta_keV:
        from .f_transitions import transition_audit
        return transition_audit(card)
    rows=[];waves={};active=set()
    for n in ('proton','neutron'):
        for p,z in ((.1,.2),(.2,-.4),(.001,.8),(0.,1.),(.1,1.),(.1,-1.)):
            k=ElasticPoint(m_chi=card.mass_GeV,m_target=.93891875434,momentum=p,cos_theta=z)
            m=card.matrix(k,n)
            reverse=SimpleNamespace(m_chi=k.m_chi,m_target=k.m_target,s=k.s,t=k.t,vectors=lambda:k.vectors()[[2,3,0,1]])
            rev=card.matrix(reverse,n)
            err=float(np.linalg.norm(rev-m.conj().T)/max(np.linalg.norm(m),1e-30))
            if err>1e-9:raise ValueError('Hermitian inverse-channel relation failed')
            f=card.f_vector(k,n)
            if f['F'] is not None:
                nz=abs(f['F'])>max(np.max(abs(f['F']))*1e-9,1e-30);active.update(np.where(nz)[0].tolist())
                reconstruction=float(np.linalg.norm(chart(k)@f['F']-m.ravel())/max(np.linalg.norm(m),1e-30))
                if reconstruction>1e-8:raise ArithmeticError('Full-spin F reconstruction failed')
            else:reconstruction=None
            rows.append(dict(nucleon=n,p=p,z=z,hermiticity_error=err,chart_status=f['status'],reconstruction_error=reconstruction))
        from .f_transitions import elastic_check_refined
        from .pole_partials import eligible,legacy_check
        if eligible(card,'fermion'):
            mass=card.mass_GeV;target=.93891875434
            energies=[p*p/(np.hypot(mass,p)+mass)+p*p/(np.hypot(target,p)+target) for p in momenta]
            waves[n]=legacy_check(card,n,energies)
        else:waves[n]=elastic_check_refined(lambda k:card.matrix(k,n),card.mass_GeV,.93891875434,momenta)
    from .f_loops import loop_checks
    cuts=loop_checks(card)
    statuses=[x['status'] for w in waves.values() for x in w['points']]
    status='numerical_unresolved' if 'numerical_unresolved' in statuses else ('physical_rejection' if 'violates_tested_tree_bound' in statuses else 'passed_finite_domain')
    return dict(status=status,spin_checks=rows,active_chart_directions=sorted(active),partial_waves=waves,cut_checks=cuts,
        full_s_matrix_certificate=False,P_C_CP_imposed=False,locality='constructed_polynomial_covariants_and_registered_poles_cuts',
        scope='finite elastic block; loop tree-bound diagnostic is not complete order-by-order unitarity')


def scalar_transition_audit(card):
    """Legacy scalar-only envelope retained for historical comparison.

    candidate_audit now calls f_transitions.transition_audit instead.

    S=1+2ia with sqrt(beta_in beta_out) normalization. Both off-diagonal
    Hermitian channel blocks have singular values bounded by this envelope.
    No claim about diagonal or other undeclared channels is made.
    """
    from .amplitude_extensions import TransitionPoint
    if card.exchanges or any(b.direction!=0 for b in card.blocks):
        raise NotImplementedError('Non-scalar unequal-mass coupled-channel unitarity not yet implemented')
    waves={};checks=[];m=card.mass_GeV;n=.93891875434;mb=m+card.delta_keV*1e-6
    for nucleon in ('proton','neutron'):
        rows=[]
        for kinetic in (.001,.01,.1):
            w=m+n+kinetic;k=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=-1.)
            xmax=-k.t/card.reference_GeV**2;y=(k.s-(m+n)**2)/card.reference_GeV**2
            bound=card.coefficient_GeV_minus2*sum(sum(abs(c)*xmax**a*abs(y)**b for (a,b),c in getattr(block,nucleon).polynomial().items()) for block in card.blocks)
            frobenius=2*bound*np.sqrt(((m+mb)**2-k.t)*(4*n*n-k.t))
            envelope=np.sqrt((2*k.momentum/w)*(2*k.momentum_out/w))*frobenius/(16*np.pi)
            rows.append(dict(kinetic_GeV=kinetic,max_abs_eigenvalue=float(envelope),status='within_tested_tree_bound' if envelope<=.5 else 'violates_tested_tree_bound',kind='rigorous_all_angle_scalar_norm_upper_bound_at_this_energy'))
        waves[nucleon]=dict(points=rows,full_s_matrix_certificate=False)
        k=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=m+n+.02,cos_theta=.23)
        mat=card.matrix(k,nucleon);rev=SimpleNamespace(m_chi=mb,m_chi_out=m,m_target=n,s=k.s,t=k.t,vectors=lambda:k.vectors()[[2,3,0,1]])
        # y uses channel threshold; only t-only coefficients have a verified inverse-channel rule here.
        if any(getattr(b,nucleon).uses_s for b in card.blocks):raise NotImplementedError('Transition s-dependence requires explicit inverse-channel coefficient relation')
        err=np.linalg.norm(card.matrix(rev,nucleon)-mat.conj().T)/max(np.linalg.norm(mat),1e-30)
        if err>1e-10:raise ValueError('Transition Hermiticity failed')
        checks.append(dict(nucleon=nucleon,hermiticity_error=float(err)))
    return dict(status='passed_finite_domain' if all(r['status']=='within_tested_tree_bound' for w in waves.values() for r in w['points']) else 'physical_rejection',
                spin_checks=checks,partial_waves=waves,active_chart_directions=[0],cut_checks=[],full_s_matrix_certificate=False,
                scope='Hermitian scalar transition only; finite energies and all-angle sufficient norm bound')
