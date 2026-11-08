"""Finite amplitude-first scalar space; regular generators, never executable text.

Generic rank four is distinct from local-module coverage and nuclear scoring.
Del Nobile 1806.01291 III A supplies a redundant seven-generator construction.
Our analytic reduction below has only constant mass/reference denominators.
All functions are finite polynomials plus explicitly factorized pole sectors.
"""
from itertools import combinations
from typing import Literal
import numpy as np
from pydantic import Field, model_validator
from .incoming_population import IncomingPopulation
from .mass_domain import MASS_MIN_GEV, MASS_MAX_GEV
from .splitting_domain import DELTA_MIN_KEV, DELTA_MAX_KEV
from .schemas import Strict, Halo, digest
from .amplitude_space import GAMMA,G5,METRIC,EPSILON,spinors,current,SIGMA
from .spin_zero import scalar_chart,project_scalar,scalar_helicity,wigner_half
from .f_grammar import Expression,ONE
from .f_loops import ScalarPairSelfEnergy
from .physics import MN_GEV
from .amplitude_numerics import fermion_denominator,t_denominator,coherent_sum

VERSION='scalar-space-1.1.0'
LABELS=('S','P','V','A','DV','DA','DT')
DIMENSIONS=dict(zip(LABELS,(5,5,6,6,8,8,9)))
CROSSING=dict(zip(LABELS,(1,1,-1,-1,-1,-1,1)))

def slash(p):return np.einsum('m,mij->ij',METRIC*p,GAMMA)
def dot(a,b):return np.dot(METRIC*a,b)

def invariants(point):
    p1,p2,p3,p4=point.vectors();k=p1+p3;l=p2+p4;q=p4-p2
    return k,l,q,dot(k,l),dot(k,q),dot(k,k)

def regular_matrices(point,reference):
    k,l,q,z,d,k2=invariants(point)
    # EPSILON is used here as epsilon^{0123}=+1, and all three inputs lowered.
    D=1j*np.einsum('mabc,a,b,c->m',EPSILON,METRIC*k,METRIC*l,METRIC*q)
    n=point.m_target;p=point.vectors();ni,no=spinors(p[1],n),spinors(p[3],n)
    extra=[slash(D)/reference**2,slash(D)@G5/reference**2,
           .5j*(slash(k)@slash(D)-slash(D)@slash(k))/reference**3]
    return np.column_stack([scalar_chart(point)]+[current(no,g,ni).reshape(4,1) for g in extra])

def reduction(point,reference):
    """Exact seven -> four coefficient map; no inversion near chart degeneracy.

    F order S,P,V,A. Generator coefficients and F all have dimension -2.
    Identities follow from Clifford anticommutation and external Dirac equations.
    """
    k,l,q,z,d,k2=invariants(point);n=point.m_target;ms=point.m_chi+getattr(point,'m_chi_out',point.m_chi);t=dot(q,q)
    R=np.zeros((4,7),complex);R[:,:4]=np.eye(4)
    R[1,4]=2j*n*d/(ms*reference**2);R[3,4]=t/reference**2
    R[0,5]=2*n*z/(ms*reference**2);R[2,5]=-(4*n*n-t)/reference**2
    # Evaluate the Lorentz Gram polynomial without subtracting O(m_chi^2)
    # invariants. Algebraically G=z^2-d^2-k^2*l^2. This vector identity
    # remains exact; in a CM frame it avoids catastrophic collinear loss.
    boost_wedge=k[0]*l[1:]-l[0]*k[1:]
    spatial_wedge=np.cross(k[1:],l[1:])
    gram=np.dot(boost_wedge,boost_wedge)-np.dot(spatial_wedge,spatial_wedge)-d*d
    R[1,6]=gram/(ms*reference**3)
    R[3,6]=2j*n*d/reference**3
    return R

class ScalarTerm(Strict):
    direction: Literal['S','P','V','A','DV','DA','DT']
    proton: Expression=ONE
    neutron: Expression=ONE
    proton_imag: Expression=Expression(op='constant',value=0.)
    neutron_imag: Expression=Expression(op='constant',value=0.)
    # x=-t/ref^2, y=(k.l)/ref^2. The latter is crossing-odd, NOT old threshold y.
    def value(self,n,x,y,inverse=False):
        z=getattr(self,n).evaluate(x,y)+1j*getattr(self,n+'_imag').evaluate(x,y)
        return np.conj(z) if inverse else z

class ScalarExchange(Strict):
    kind: Literal['scalar_t','vector_t','scalar_pair_loop_t','fermion_s','fermion_u']
    mass_GeV: float=Field(gt=0)
    dark: float=1.
    dark_imag: float=0.
    proton: tuple[float,float]=(1.,0.)
    neutron: tuple[float,float]=(1.,0.)
    # For s/u exchange, the two tuples are the incoming/outgoing scalar vertices,
    # separately for p/n. Gamma=gS+i*gP*gamma5, real vertex couplings in v1.
    proton_out: tuple[float,float] | None=None
    neutron_out: tuple[float,float] | None=None
    intermediate_GeV: tuple[float,float] | None=None
    kappa_GeV: float | None=Field(default=None,ge=0)
    @model_validator(mode='after')
    def valid(self):
        loop=self.kind=='scalar_pair_loop_t'
        if loop != (self.intermediate_GeV is not None and self.kappa_GeV is not None):raise ValueError('Declared loop states and coupling required only for loop')
        if not loop and (self.intermediate_GeV is not None or self.kappa_GeV is not None):raise ValueError('Unused loop metadata')
        if self.intermediate_GeV and min(self.intermediate_GeV)<=0:raise ValueError('Positive loop masses required')
        fermion=self.kind.startswith('fermion_')
        if fermion != (self.proton_out is not None and self.neutron_out is not None):raise ValueError('Fermion exchange requires both endpoint vertices')
        if not fermion and (self.proton_out is not None or self.neutron_out is not None):raise ValueError('Unused endpoint vertex')
        return self
    def loop(self):
        if self.kind!='scalar_pair_loop_t':raise ValueError('No loop')
        return ScalarPairSelfEnergy(mediator_GeV=self.mass_GeV,intermediate_GeV=self.intermediate_GeV[0],second_intermediate_GeV=self.intermediate_GeV[1],kappa_GeV=self.kappa_GeV)
    def matrix(self,point,n,reference,*,inverse=False,tree=False):
        p1,p2,p3,p4=point.vectors();k,l,q,z,d,k2=invariants(point);ms=point.m_chi+getattr(point,'m_chi_out',point.m_chi)
        g,h=getattr(self,n);ni,no=spinors(p2,point.m_target),spinors(p4,point.m_target)
        if self.kind.startswith('fermion_'):
            a,b=getattr(self,n+'_out');Gi=g*np.eye(4)+1j*h*G5;Go=a*np.eye(4)+1j*b*G5
            if inverse:Gi,Go=Go,Gi
            r=p1+p2 if self.kind=='fermion_s' else p2-p3
            # u: absorption/emission vertex order is opposite to s.
            numerator=(Go@(slash(r)+self.mass_GeV*np.eye(4))@Gi if self.kind=='fermion_s'
                       else Gi@(slash(r)+self.mass_GeV*np.eye(4))@Go)
            den=fermion_denominator(point,self.mass_GeV,self.kind[-1])
        else:
            den=t_denominator(self.mass_GeV,point.t)
            if self.kind=='vector_t':
                numerator=slash(k)@(g*np.eye(4)+h*G5)-d/self.mass_GeV**2*slash(q)@(g*np.eye(4)+h*G5)
            else:numerator=ms*(g*np.eye(4)+1j*h*G5)
        factor=1/den
        if self.kind=='scalar_pair_loop_t' and not tree:factor=self.loop().coefficients(point.t)['total']
        dark=complex(self.dark,self.dark_imag)
        if inverse:dark=dark.conjugate()
        return reference**2*dark*factor*current(no,numerator,ni)

def _paired_scalar_exchanges(exchanges):
    """Exact structural pairing, shared by the amplitude and matching routes."""
    used=set()
    for i,e in enumerate(exchanges):
        if i in used:continue
        pair=None
        if e.kind=='scalar_t':
            key=e.model_dump(exclude={'mass_GeV','dark','dark_imag'})
            for j in range(i+1,len(exchanges)):
                f=exchanges[j]
                if j not in used and f.kind=='scalar_t' and f.model_dump(exclude={'mass_GeV','dark','dark_imag'})==key and f.dark==-e.dark and f.dark_imag==-e.dark_imag:
                    pair=j;break
        if pair is not None:used.add(pair)
        yield e,None if pair is None else exchanges[pair]


def scalar_exchange_blocks(exchanges,point,n,reference,*,inverse=False,tree=False):
    """Sew scalar poles using the exact correlated propagator difference.

    1/(M1²-t)-1/(M2²-t)=(M2-M1)(M2+M1)/[(M1²-t)(M2²-t)].
    Unregistered correlations still use the numerical resolution guard.
    """
    pieces=[]
    for e,f in _paired_scalar_exchanges(exchanges):
        if f is None:
            pieces.append(e.matrix(point,n,reference,inverse=inverse,tree=tree))
        else:
            if e.mass_GeV==f.mass_GeV:
                pieces.append(np.zeros((2,2),complex)) # Exact canceled residue, not clipping.
            else:
                ratio=(f.mass_GeV-e.mass_GeV)*(f.mass_GeV+e.mass_GeV)/t_denominator(f.mass_GeV,point.t)
                pieces.append(e.matrix(point,n,reference,inverse=inverse,tree=tree)*ratio)
    return pieces


class ScalarSpace(Strict):
    name: str
    species: Literal['complex_elastic','real_elastic','complex_transition','real_transition']='complex_elastic'
    mass_GeV: float=Field(ge=MASS_MIN_GEV,le=MASS_MAX_GEV)
    delta_keV: float=Field(ge=DELTA_MIN_KEV,le=DELTA_MAX_KEV,default=0.)
    reference_GeV: float=Field(gt=0,default=.25)
    coefficient_GeV_minus2: float=Field(gt=0,default=1e-6)
    max_dimension: int=Field(ge=5,le=12,default=8,strict=True)
    terms: tuple[ScalarTerm,...]=Field(default=(),max_length=128)
    exchanges: tuple[ScalarExchange,...]=Field(default=(),max_length=8)
    halo: Halo=Field(default_factory=Halo)
    population: IncomingPopulation=Field(default_factory=IncomingPopulation)
    @model_validator(mode='after')
    def valid(self):
        if self.mass_GeV+self.delta_keV*1e-6 <= 0:raise ValueError('Outgoing mass must be positive')
        if not self.terms and not self.exchanges:raise ValueError('Empty scalar amplitude')
        if self.species.endswith('_elastic') and self.delta_keV:raise ValueError('Diagonal scalar requires delta=0')
        for term in self.terms:
            for n in ('proton','neutron'):
                for imag in ('','_imag'):
                    poly=getattr(term,n+imag).polynomial()
                    if self.species.endswith('_elastic') and imag and poly:raise ValueError('Diagonal contact coefficients must be real; absorptive pieces require cuts')
                    for (a,b),v in poly.items():
                        if DIMENSIONS[term.direction]+2*(a+b)>self.max_dimension:raise ValueError('Local derivative/dimension truncation exceeded')
                        parity=CROSSING[term.direction]*(-1)**b
                        if self.species=='real_elastic' and parity!=1:raise ValueError('Real scalar crossing parity violated')
                        if self.species=='real_transition' and ((parity==1 and imag) or (parity==-1 and not imag)):raise ValueError('Real transition requires crossing-even real / crossing-odd imaginary coefficients')
        if self.species.endswith('_elastic') and any(e.dark_imag for e in self.exchanges):raise ValueError('Diagonal tree-pole couplings must be Hermitian')
        if self.species.endswith('_elastic'):
            for e in self.exchanges:
                if e.kind.startswith('fermion_'):
                    if e.proton_out!=e.proton or e.neutron_out!=e.neutron:
                        raise ValueError('A diagonal fermion pole requires identical Hermitian endpoint vertices')
                    if e.dark<0:
                        raise ValueError('A diagonal fermion pole residue has nonnegative coupling norm')
        if self.species=='real_transition':
            for e in self.exchanges:
                if e.kind.startswith('fermion_'):raise ValueError('Real transition s/u poles require crossing closure')
                if (e.kind=='vector_t' and e.dark) or (e.kind!='vector_t' and e.dark_imag):raise ValueError('Real transition pole crossing phase is incorrect')
        if self.species=='real_elastic':
            # Non-crossing-closed exchange collections are rejected rather than
            # assumed legal. t-scalar sectors are already even.
            if any(e.kind not in ('scalar_t','scalar_pair_loop_t') for e in self.exchanges):raise ValueError('Real scalar pole sector needs explicit crossing closure; currently t-scalar only')
        return self
    @property
    def identity(self):return digest(self.model_dump(mode='json',exclude={'name'}))
    def coefficients(self,point,n='proton',inverse=False):
        if n not in ('proton','neutron'):raise ValueError('Unknown nucleon')
        x=-point.t/self.reference_GeV**2;y=invariants(point)[3]/self.reference_GeV**2
        out=np.zeros(7,complex)
        for term in self.terms:out[LABELS.index(term.direction)]+=term.value(n,x,y,inverse)
        return out*self.coefficient_GeV_minus2
    def matrix(self,point,n='proton',*,inverse=False,tree=False):
        matrices=regular_matrices(point,self.reference_GeV)
        pieces=[(matrices[:,i]*c).reshape(2,2) for i,c in enumerate(self.coefficients(point,n,inverse)) if c!=0]
        pieces.extend(self.coefficient_GeV_minus2*m for m in scalar_exchange_blocks(self.exchanges,point,n,self.reference_GeV,inverse=inverse,tree=tree))
        out=coherent_sum(pieces,(2,2))
        if not np.isfinite(out).all():raise ArithmeticError('Nonfinite full scalar spin matrix')
        return out
    def f_vector(self,point,n='proton',*,inverse=False):
        if self.exchanges:
            b=scalar_chart(point);scale=np.linalg.norm(b,axis=0)
            if np.any(scale==0) or np.linalg.cond(b/scale)>1e10:
                return dict(status='coordinate_degenerate_use_regular_matrix',F=None,relative_error=None)
            f=np.linalg.solve(b/scale,self.matrix(point,n,inverse=inverse).ravel())/scale
            err=float(np.linalg.norm(b@f-self.matrix(point,n,inverse=inverse).ravel())/max(np.linalg.norm(self.matrix(point,n,inverse=inverse)),1e-30))
            return dict(status='numerical_pole_projection',F=f,relative_error=err)
        f=reduction(point,self.reference_GeV)@self.coefficients(point,n,inverse)
        return dict(status='analytic_polynomial_contact_map',F=f,relative_error=None)


def contact_slots(max_dimension=8,real=False):
    """Every monomial of the declared finite regular generating set, not independent count."""
    rows=[]
    for label in LABELS:
        for a in range(max(0,(max_dimension-DIMENSIONS[label])//2+1)):
            for b in range((max_dimension-DIMENSIONS[label])//2-a+1):
                if real and CROSSING[label]*(-1)**b!=1:continue
                rows.append(dict(direction=label,t_power=a,crossing_power=b,operator_dimension=DIMENSIONS[label]+2*(a+b)))
    return rows


def supports(labels=('S','P','V','A')):
    return [tuple(c) for k in range(1,len(labels)+1) for c in combinations(labels,k)]


def compile_space(card,*,tree=False):
    """Explicit leading one-body map. O3 is computed but nuclear scoring gated.

    No threshold substitution for s dependence. DA is kept as a regular block,
    avoiding catastrophic subtraction of S and V near the NR limit.
    """
    if any(any(getattr(t,n+i).uses_s for n in ('proton','neutron') for i in ('','_imag')) for t in card.terms):
        raise NotImplementedError('s-dependent scalar F requires intrinsic higher-velocity nuclear currents')
    if any(t.direction=='DT' for t in card.terms):raise NotImplementedError('DT contains velocity-squared nucleon currents')
    if any(e.kind.startswith('fermion_') for e in card.exchanges):raise NotImplementedError('s/u exchange nuclear embedding is not a t-only coefficient')
    def coefficients(t):
        t=np.atleast_1d(np.asarray(t,float));x=-t/card.reference_GeV**2;c=np.zeros((len(t),15,2),complex);n=MN_GEV;delta=card.delta_keV*1e-6
        for term in card.terms:
            h=np.array([np.broadcast_to(term.value(N,x,0),x.shape) for N in ('proton','neutron')]).T*card.coefficient_GeV_minus2
            if term.direction in ('S','V'):c[:,0]+=h
            elif term.direction=='P':c[:,9]-=h
            elif term.direction=='A':c[:,6]-=2*h;c[:,9]+=2j*delta*n/(-t[:,None])*h
            elif term.direction=='DV':c[:,6]+=-2*t[:,None]/card.reference_GeV**2*h
            elif term.direction=='DA':c[:,2]+=4*n*n/card.reference_GeV**2*h
        for e,paired in _paired_scalar_exchanges(card.exchanges):
            if paired is not None and e.mass_GeV==paired.mass_GeV:continue
            den=np.array([t_denominator(e.mass_GeV,float(z)) for z in t]);f=1/den
            if paired is not None:
                f*=(paired.mass_GeV-e.mass_GeV)*(paired.mass_GeV+e.mass_GeV)/np.array([t_denominator(paired.mass_GeV,float(z)) for z in t])
            if e.kind=='scalar_pair_loop_t' and not tree:f=np.array([e.loop().coefficients(float(z))['total'] for z in t])
            f=f*card.coefficient_GeV_minus2*card.reference_GeV**2*complex(e.dark,e.dark_imag)
            for j,N in enumerate(('proton','neutron')):
                g,h=getattr(e,N)
                if e.kind=='vector_t':
                    c[:,0,j]+=f*g;c[:,6,j]-=2*f*h
                    c[:,9,j]+=2j*delta*n*f*h*((-t)**-1+e.mass_GeV**-2)
                else:c[:,0,j]+=f*g;c[:,9,j]-=f*h
        return c
    return coefficients


def nr_matrix(c,q,v):
    return c[0]*np.eye(2)+c[2]*1j*q/MN_GEV*v*SIGMA[1]/2+c[6]*v*SIGMA[0]/2+c[9]*1j*q/MN_GEV*SIGMA[2]/2


def matching_check(card,scaled=False):
    from .f_matching import point_qv
    from .f_transitions import transition_qv
    rows=[]
    for scale in ((.04,.02) if scaled else (1.,)):
        cc=card.model_copy(update={'delta_keV':card.delta_keV*scale**2});fn=compile_space(cc)
        for q0 in ((.03,.11,.3) if scaled else (.005,.05,.15,.30,.45)):
            for v0 in (.0005,.002):
                q,v=q0*scale,v0*scale;p=transition_qv(card.mass_GeV,q,v,cc.delta_keV*1e-6) if cc.delta_keV else point_qv(card.mass_GeV,q,v)
                c=fn([p.t])[0]
                for j,N in enumerate(('proton','neutron')):
                    exact=cc.matrix(p,N)/(4*cc.mass_GeV*MN_GEV);got=nr_matrix(c[:,j],q,v)
                    error=float(np.linalg.norm(exact-got)/max(np.linalg.norm(exact),1e-30));rows.append(dict(nucleon=N,q=q,v=v,scale=scale,relative_error=error))
    tol=1e-4 if scaled else .1;error=max(r['relative_error'] for r in rows)
    if error>tol:raise NotImplementedError(f'Full scalar remainder {error:.6g}>{tol}; higher-order/cancellation unresolved')
    return dict(maximum_relative_error=error,tolerance=tol,points=rows,status='passed_free_nucleon',nuclear_error_bound=False)


def nuclear_gate(card):
    compile_space(card)
    if any(t.direction=='DA' and any(getattr(t,n+i).polynomial() for n in ('proton','neutron') for i in ('','_imag')) for t in card.terms):
        from .response_capability import MissingNuclearResponse
        raise MissingNuclearResponse('O3 needs consistent natural-Xe Phi-double-prime and M interference; Xe124/Xe126 inputs missing',operators=[3],backend='legacy_hybrid')
    return dict(status='eligible_leading_subset',operators=[1,7,10],complete_scalar_nuclear_space=False)


def rate(card,energy,bank,return_audit=False):
    from .f_nuclear import SPINS,response_amplitudes,velocity_moment
    from .external_o1 import nuclei
    from .physics import KEV_GEV,C_CMS,DAY_SECONDS,GEV2_CM2,vmin,eta,helm_squared
    nuclear_gate(card);e=np.asarray(energy,float)
    if e.ndim!=1 or np.any(e<1) or np.any(e>700) or not np.isfinite(e).all():raise ValueError('No recoil extrapolation')
    coefficients=compile_space(card);loop=any(x.kind=='scalar_pair_loop_t' for x in card.exchanges);ct=compile_space(card,tree=True) if loop else None
    result=np.zeros(len(e));ops=set();maxcorrection=0.
    for iso in nuclei('Xe'):
        A=iso['A'];ma=iso['nuclear_mass_GeV'];J=SPINS.get(A,0.);q=np.sqrt(2*ma*e*KEV_GEV);c=coefficients(-q*q)
        ops.update((np.where(np.any(c!=0,axis=(0,2)))[0]+1).tolist());W=bank.tables(A,e).copy() if A in SPINS else np.zeros((len(e),8,2,2))
        charge=np.array([A,108-A]);W[:,0]=(2*J+1)/(16*np.pi)*helm_squared(q,A)[:,None,None]*np.outer(charge,charge)
        a0,a1=response_amplitudes(c,q,W,J)
        if loop:
            tree=ct(-q*q);l0,l1=response_amplitudes(c-tree,q,W,J);t0,t1=response_amplitudes(tree,q,W,J);a0-=l0;a1-=l1
            for full,base in ((a0,t0),(a1,t1)):
                if np.any(full<0) or np.any((base==0)&(full!=0)):raise NotImplementedError('Fixed-order loop cancellation unresolved')
                mask=base>0
                if mask.any():maxcorrection=max(maxcorrection,float(np.max(abs(full[mask]/base[mask]-1))))
            if maxcorrection>.3:raise NotImplementedError('Fixed-order rate correction exceeds 30%')
        vm=vmin(e,card.mass_GeV,ma,card.delta_keV)
        result+=iso['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*ma/(2*np.pi)*(a0*eta(vm,card.halo)+a1*velocity_moment(vm,card.halo))
    if np.any(result<0) or not np.isfinite(result).all():raise ArithmeticError('Invalid scalar spectrum; no clipping')
    audit=dict(version=VERSION,operators=sorted(ops),nuclear_bank_hash=bank.hash,maximum_loop_rate_correction=maxcorrection,
        nuclear_complete=False,assumptions=['leading one-body currents','old Helm density and odd-Xe spin bank','uncertified high-q accuracy'])
    from .incoming_population import apply_population
    result=apply_population(card,result,audit)
    return (result,audit) if return_audit else result


def unitarity_check(card):
    from .pole_partials import eligible
    if eligible(card,'scalar'):
        from .unitarity_gate import audit,UnitarityPolicy
        return audit(card,'scalar',UnitarityPolicy(energies_GeV=(.001,.01,.1),geometric_midpoints=False))
    from .amplitude_extensions import TransitionPoint
    m=card.mass_GeV;mb=m+card.delta_keV*1e-6;n=MN_GEV;rows=[];mu=(-.5,.5)
    for N in ('proton','neutron'):
        for energy in (.001,.01,.1):
            w=max(m,mb)+n+energy
            for jmax in (4.5,8.5,12.5):
                coarse,beta=project_scalar(lambda p:card.matrix(p,N),m,mb,n,w,j_max=jmax,order=64)
                fine,_=project_scalar(lambda p:card.matrix(p,N),m,mb,n,w,j_max=jmax,order=128)
                rev,_=project_scalar(lambda p:card.matrix(p,N,inverse=True),mb,m,n,w,j_max=jmax,order=128)
                size=max(np.max(abs(fine)),1e-30);quad=float(np.max(abs(coarse-fine))/size);herm=float(np.max(abs(rev-fine.conj().transpose(0,2,1)))/size);err=[]
                for z in (-.83,-.21,.37,.91):
                    theta=np.arccos(z);got=np.zeros((2,2),complex)
                    for a,J in enumerate(np.arange(.5,jmax+.1,1)):
                        for f,mf in enumerate(mu):
                            for i,mi in enumerate(mu):got[f,i]+=16*np.pi/beta*(2*J+1)*fine[a,f,i]*wigner_half(J,mi,mf,theta)
                    p=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=z);ex=scalar_helicity(card.matrix(p,N),theta)
                    err.append(float(np.linalg.norm(got-ex)/max(np.linalg.norm(ex),1e-30)))
                if max(err)<2e-7 and quad<2e-8 and herm<2e-8:break
            else:raise ArithmeticError('Scalar partial-wave quadrature/reconstruction/inverse channel unresolved')
            bound=float(max(np.linalg.svd(a,compute_uv=False)[0] for a in fine));rows.append(dict(nucleon=N,kinetic_GeV=energy,Jmax=jmax,bound=bound,quadrature=quad,hermiticity=herm,reconstruction=max(err)))
    return dict(points=rows,largest=max(r['bound'] for r in rows),full_s_matrix_certificate=False,
                scope='necessary finite-energy tree/block norm; loop cut checks separate, no all-order unitary completion')
