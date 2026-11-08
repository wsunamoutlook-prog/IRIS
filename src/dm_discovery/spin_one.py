"""Massive vector--nucleon amplitudes; generic coordinates != scoring coverage.

Metric +---, canonical Cartesian physical vector polarizations, ubar u=2m.
The 36-column chart is only a generic coordinate system. Stable regular
covariants evaluate the amplitude even when that chart loses rank. The scored
I/R/Q x S/P/V/A and JA/JV subset has DM spin ranks 0,1,2 and a t-only leading one-body
embedding. Arbitrary regular contractions are constructible, but not silently
assigned this restricted nuclear response. No Lagrangian is used.
"""
from itertools import product, combinations
from types import SimpleNamespace
from typing import Literal
import numpy as np
from pydantic import Field, model_validator
from .incoming_population import IncomingPopulation
from .mass_domain import MASS_MIN_GEV, MASS_MAX_GEV
from .splitting_domain import DELTA_MIN_KEV, DELTA_MAX_KEV
from .schemas import Strict, Halo, digest
from .amplitude_space import (METRIC, EPSILON, CLIFFORD, RANK, _pairings,
                              current, spinors)
from .spin_zero import scalar_chart, wigner_half
from .scalar_space import ScalarSpace, ScalarTerm, ScalarExchange, compile_space, nr_matrix, scalar_exchange_blocks
from .f_grammar import Expression, ONE
from .physics import MN_GEV
from .amplitude_numerics import coherent_sum

VERSION = 'massive-vector-1.4.0'
ZERO = Expression(op='constant', value=0.)


def polarizations(p, mass):
    """Rotationless boost of three rest-frame unit vectors, columns eps^mu_i."""
    p = np.asarray(p, float)
    if mass <= 0 or p[0] <= 0:
        raise ValueError('Positive massive on-shell external state required')
    if abs(p[0]-np.hypot(mass, np.linalg.norm(p[1:]))) > 1e-10*max(p[0],mass):
        raise ValueError('Vector external momentum is off shell')
    return np.vstack((p[1:]/mass, np.eye(3)+np.outer(p[1:],p[1:])/(mass*(p[0]+mass))))


def reverse_point(point):
    p=point.vectors()
    return SimpleNamespace(m_chi=getattr(point,'m_chi_out',point.m_chi),
        m_chi_out=point.m_chi,m_target=point.m_target,s=point.s,t=point.t,
        vectors=lambda:p[[2,3,0,1]])


def vector_factors(point, reference):
    p1,p2,p3,p4=point.vectors();mb=getattr(point,'m_chi_out',point.m_chi)
    eo=polarizations(p3,mb);ei=polarizations(p1,point.m_chi)
    q=p1-p3;k=p1+p3
    I=-eo.conj().T@np.diag(METRIC)@ei
    Q=np.outer(eo.conj().T@(METRIC*q),ei.T@(METRIC*q))/reference**2
    # Numerical EPSILON[0123]=+1; R -> i S_chi.q/reference in this convention.
    R=np.einsum('mnrs,ma,nb,r,s->ab',EPSILON,eo.conj(),ei,k,q)/((point.m_chi+mb)*reference)
    return np.array([I,R,Q])


def chart(point, reference=.25):
    """9 vector dyads x 4 nucleon directions, rank 36 on generic patches.

    l,q and epsilon(p1,p2,p3) span the physical vector space on either leg at
    noncollinear momenta. Constant reference/mass factors normalize dimensions;
    no Gram determinant is divided out when evaluating the chart.
    """
    p1,p2,p3,p4=point.vectors();q=p1-p3;l=p2+p4
    normal=np.einsum('mabc,a,b,c->m',EPSILON,METRIC*p1,METRIC*p2,METRIC*p3)
    axes=np.array([l/reference,q/reference,normal/reference**3])
    eo=polarizations(p3,getattr(point,'m_chi_out',point.m_chi))
    ei=polarizations(p1,point.m_chi)
    left=eo.conj().T@(METRIC[:,None]*axes.T);right=ei.T@(METRIC[:,None]*axes.T)
    n=scalar_chart(point)
    return np.column_stack([np.kron(np.outer(left[:,i],right[:,j]),n[:,a].reshape(2,2)).ravel()
                            for i,j,a in product(range(3),range(3),range(4))])


class VectorContact(Strict):
    """All metric/epsilon contractions at a declared finite derivative grade.

    Slots: outgoing eps*, incoming eps, nucleon Clifford indices, momenta.
    This is a redundant spanning construction, not a minimal SCT quotient.
    """
    nucleon: Literal['S','P','V','A','T']
    momenta: tuple[Literal['k','l','q'],...]=Field(default=(),max_length=3)
    pairs: tuple[tuple[int,int],...]=()
    epsilon: tuple[int,...]=()
    component: Literal['hermitian','antihermitian']='hermitian'
    crossing: Literal['unrestricted','even','odd']='unrestricted'
    @model_validator(mode='after')
    def valid(self):
        n=2+RANK[self.nucleon]+len(self.momenta)
        used=[i for pair in self.pairs for i in pair]+list(self.epsilon)
        if len(self.epsilon) not in (0,4) or sorted(used)!=list(range(n)):
            raise ValueError('Every Lorentz slot must occur exactly once')
        return self
    @property
    def operator_dimension(self):return 5+len(self.momenta)
    def raw(self,point,reference):
        p1,p2,p3,p4=point.vectors();mb=getattr(point,'m_chi_out',point.m_chi)
        eo=polarizations(p3,mb);ei=polarizations(p1,point.m_chi)
        n=2+RANK[self.nucleon]+len(self.momenta);lab=list('abcdefg'[:n])
        for a,b in self.pairs:lab[b]=lab[a]
        args=[eo.conj(),ei,current(spinors(p4,point.m_target),CLIFFORD[self.nucleon],spinors(p2,point.m_target))]
        subs=[lab[0]+'i',lab[1]+'j',''.join(lab[2:2+RANK[self.nucleon]])+'uv']
        momenta=dict(k=p1+p3,l=p2+p4,q=p1-p3)
        for a,key in enumerate(self.momenta):args.append(momenta[key]);subs.append(lab[2+RANK[self.nucleon]+a])
        for a,b in self.pairs:args.append(METRIC);subs.append(lab[a])
        if self.epsilon:args.append(EPSILON);subs.append(''.join(lab[i] for i in self.epsilon))
        value=np.einsum(','.join(subs)+'->iujv',*args).reshape(6,6)
        return value*(point.m_chi+mb)/reference**len(self.momenta)
    def crossed(self):
        """Dark-leg crossing: exchange polarization slots, k -> -k, q fixed.

        No change to nucleon slots. Coefficients use amplitude normalization;
        there is no implicit field-theory combinatorial factor of two.
        """
        perm=lambda a:1-a if a in (0,1) else a
        term=self.model_copy(update={'pairs':tuple(tuple(perm(a) for a in pair) for pair in self.pairs),
            'epsilon':tuple(perm(a) for a in self.epsilon),'crossing':'unrestricted'})
        return (-1)**self.momenta.count('k'),term
    def projected_raw(self,point,reference):
        raw=self.raw(point,reference)
        if self.crossing!='unrestricted':
            sign,term=self.crossed();parity=1 if self.crossing=='even' else -1
            raw=(raw+parity*sign*term.raw(point,reference))/2
        return raw
    def matrix(self,point,reference):
        raw=self.projected_raw(point,reference);back=self.projected_raw(reverse_point(point),reference).conj().T
        return (raw+back)/2 if self.component=='hermitian' else (raw-back)/(2j)


def contact_generators(max_dimension=8):
    if max_dimension not in (5,6,7,8):raise ValueError('Finite vector contraction grammar d<=8 only')
    for nucleon in RANK:
        for degree in range(max_dimension-4):
            for momenta in product(('k','l','q'),repeat=degree):
                n=2+RANK[nucleon]+degree
                if n%2:continue
                for eps in [()]+list(combinations(range(n),4)):
                    for pairs in _pairings(tuple(i for i in range(n) if i not in eps)):
                        for component in ('hermitian','antihermitian'):
                            yield VectorContact(nucleon=nucleon,momenta=momenta,pairs=pairs,epsilon=eps,component=component)


class VectorTerm(ScalarTerm):
    direction: Literal['S','P','V','A']='S'
    tensor: Literal['I','R','Q','JA','JV','TA','TV']='I'
    contact: VectorContact | None=None
    chart_direction: int | None=Field(default=None,ge=0,le=35,strict=True)
    @model_validator(mode='after')
    def regular_contract(self):
        if self.chart_direction is not None and (self.contact is not None or self.tensor!='I' or self.direction!='S'):
            raise ValueError('Indexed Hermitian chart and regular tensors are alternative coordinates')
        if self.tensor in ('JA','JV','TA','TV') and self.direction!='S':
            raise ValueError('Contracted vector currents already specify the nucleon bilinear')
        if self.contact is not None and (self.tensor!='I' or self.direction!='S'):
            raise ValueError('Contact and named factorized tensor are alternative coordinates')
        return self
    @property
    def operator_dimension(self):
        if self.chart_direction is not None:
            from .vector_chart import dimension
            return dimension(self.chart_direction)
        if self.contact:return self.contact.operator_dimension
        if self.tensor in ('JA','JV','TA','TV'):return 6
        return (5 if self.direction in ('S','P') else 6)+(0 if self.tensor=='I' else 2)


class VectorExchange(ScalarExchange):
    """Factorized scalar exchange between vector and nucleon external states.

    The scalar propagator may carry the declared two-scalar self-energy.
    External three-point factors are I or Q and ubar(gS+i gP gamma5)u.
    No vector mediator or generic vertex/box-loop registration is implied.
    """
    kind: Literal['scalar_t','scalar_pair_loop_t']
    tensor: Literal['I','Q']='I'


def crossing_parity(term):
    if term.contact:
        if term.contact.crossing=='unrestricted':raise ValueError('Real-vector contact needs an explicit even/odd crossing projector')
        return 1 if term.contact.crossing=='even' else -1
    return -1 if term.direction in ('V','A') else 1


class VectorSpace(Strict):
    name: str
    species: Literal['complex_elastic','complex_transition','real_elastic','real_transition']='complex_elastic'
    mass_GeV: float=Field(ge=MASS_MIN_GEV,le=MASS_MAX_GEV)
    delta_keV: float=Field(ge=DELTA_MIN_KEV,le=DELTA_MAX_KEV,default=0.)
    reference_GeV: float=Field(gt=0,default=.25)
    coefficient_GeV_minus2: float=Field(gt=0,default=1e-6)
    max_dimension: int=Field(ge=5,le=12,default=8,strict=True)
    terms: tuple[VectorTerm,...]=Field(default=(),max_length=128)
    exchanges: tuple[VectorExchange,...]=Field(default=(),max_length=8)
    halo: Halo=Field(default_factory=Halo)
    population: IncomingPopulation=Field(default_factory=IncomingPopulation)
    @model_validator(mode='after')
    def valid(self):
        if self.mass_GeV+self.delta_keV*1e-6 <= 0:raise ValueError('Outgoing mass must be positive')
        if not self.terms and not self.exchanges:raise ValueError('Empty vector amplitude')
        if self.species.endswith('_elastic') and self.delta_keV:raise ValueError('Diagonal vector requires delta=0')
        for term in self.terms:
            if term.chart_direction is not None and self.species.startswith('real'):
                raise ValueError('Indexed vector chart has no registered real-species crossing projector')
            for n in ('proton','neutron'):
                for imag in ('','_imag'):
                    poly=getattr(term,n+imag).polynomial()
                    if self.species.endswith('_elastic') and imag and poly:raise ValueError('Elastic tree contact must be Hermitian, not arbitrary complex')
                    if any(term.operator_dimension+2*(a+b)>self.max_dimension for a,b in poly):
                        raise ValueError('Vector derivative/mass-dimension truncation exceeded')
                    if self.species.startswith('real'):
                        for a,b in poly:
                            parity=crossing_parity(term)*(-1)**b
                            if self.species=='real_elastic' and parity!=1:raise ValueError('Real vector crossing parity violated')
                            if self.species=='real_transition' and ((parity==1 and imag) or (parity==-1 and not imag)):
                                raise ValueError('Real transition requires crossing-even real / crossing-odd imaginary coefficients')
        if self.species.endswith('_elastic') or self.species.startswith('real'):
            if any(e.dark_imag for e in self.exchanges):raise ValueError('This scalar pole is crossing even and requires real diagonal/real-species coupling')
        return self
    @property
    def identity(self):return digest(self.model_dump(mode='json',exclude={'name'}))
    def matrix(self,point,n='proton',*,inverse=False,tree=False):
        if n not in ('proton','neutron'):raise ValueError('Unknown nucleon')
        p1,p2,p3,p4=point.vectors();x=-point.t/self.reference_GeV**2
        y=np.dot(METRIC*(p1+p3),p2+p4)/self.reference_GeV**2
        d=vector_factors(point,self.reference_GeV);nc=scalar_chart(point);pieces=[]
        for t in self.terms:
            if t.chart_direction is not None:
                from .vector_chart import matrix as chart_matrix
                tensor=chart_matrix(point,self.reference_GeV,t.chart_direction)
            elif t.tensor in ('JA','JV','TA','TV'):
                ms=point.m_chi+getattr(point,'m_chi_out',point.m_chi)
                eo=polarizations(p3,getattr(point,'m_chi_out',point.m_chi));ei=polarizations(p1,point.m_chi)
                if t.tensor in ('JA','JV'):
                    J=1j*np.einsum('mnrs,na,rb,s->mab',EPSILON,METRIC[:,None]*eo.conj(),METRIC[:,None]*ei,METRIC*(p1+p3))/ms
                else:
                    q=p1-p3;oq=eo.conj().T@(METRIC*q);iq=ei.T@(METRIC*q)
                    J=1j*(np.einsum('a,mb->mab',oq,ei)+np.einsum('ma,b->mab',eo.conj(),iq))/(4*self.reference_GeV)
                N=current(spinors(p4,point.m_target),CLIFFORD['A' if t.tensor in ('JA','TA') else 'V'],spinors(p2,point.m_target))
                tensor=ms*np.einsum('m,mab,mij->aibj',METRIC,J,N).reshape(6,6)
            else:
                tensor=t.contact.matrix(point,self.reference_GeV) if t.contact else np.kron(d['IRQ'.index(t.tensor)],nc[:,'SPVA'.index(t.direction)].reshape(2,2))
            pieces.append(t.value(n,x,y,inverse)*tensor)
        for tensor in ('I','Q'):
            scalar=[ScalarExchange(**e.model_dump(exclude={'tensor'})) for e in self.exchanges if e.tensor==tensor]
            pieces.extend(np.kron(d['IRQ'.index(tensor)],m) for m in scalar_exchange_blocks(scalar,point,n,self.reference_GeV,inverse=inverse,tree=tree))
        out=coherent_sum(pieces,(6,6))*self.coefficient_GeV_minus2
        if not np.isfinite(out).all():raise ArithmeticError('Nonfinite vector amplitude')
        return out
    def f_vector(self,point,n='proton'):
        A=chart(point,self.reference_GeV);scale=np.linalg.norm(A,axis=0)
        if np.any(scale==0) or np.linalg.cond(A/scale)>1e10:
            return dict(status='coordinate_degenerate_use_regular_matrix',F=None,relative_error=None)
        M=self.matrix(point,n).ravel();F=np.linalg.solve(A/scale,M)/scale
        err=float(np.linalg.norm(A@F-M)/max(np.linalg.norm(M),1e-30))
        if err>1e-8:raise ArithmeticError('36-component reconstruction unresolved')
        return dict(status='generic_patch_projection',F=F,relative_error=err)


def compile_space_vector(card,*,tree=False):
    if any(t.chart_direction is not None for t in card.terms):
        raise NotImplementedError('Indexed vector directions require the gated five-current matcher')
    if any(t.tensor in ('TA','TV') for t in card.terms):
        raise NotImplementedError('Tensor-current coefficients use compile_irreducible, not the legacy array')
    if any(t.contact for t in card.terms):raise NotImplementedError('General vector contraction needs independent NR/current matching; no surrogate score')
    groups=[]
    for tensor in 'IRQ':
        terms=tuple(ScalarTerm(**t.model_dump(exclude={'tensor','contact','chart_direction'})) for t in card.terms if t.tensor==tensor)
        exchanges=tuple(ScalarExchange(**e.model_dump(exclude={'tensor'})) for e in card.exchanges if e.tensor==tensor)
        if terms or exchanges:
            c=ScalarSpace(name=card.name,species=card.species,mass_GeV=card.mass_GeV,delta_keV=card.delta_keV,
                reference_GeV=card.reference_GeV,coefficient_GeV_minus2=card.coefficient_GeV_minus2,terms=terms,exchanges=exchanges,halo=card.halo)
            groups.append(compile_space(c,tree=tree))
        else:groups.append(None)
    def coefficients(t):
        t=np.atleast_1d(t);out=np.zeros((len(t),4,15,2),complex)
        for a,fn in enumerate(groups):
            if fn:out[:,a]=fn(t)
        for term in card.terms:
            if term.tensor not in ('JA','JV'):continue
            if any(getattr(term,N+i).uses_s for N in ('proton','neutron') for i in ('','_imag')):
                raise NotImplementedError('s-dependent vector spin current needs intrinsic-velocity matching')
            h=card.coefficient_GeV_minus2*np.array([np.broadcast_to(term.value(N,-t/card.reference_GeV**2,0),t.shape) for N in ('proton','neutron')]).T
            if term.tensor=='JA':out[:,3,3]-=2*h
            else:
                out[:,3,7]+=h;out[:,3,8]-=h
                out[:,3,10]-=1j*card.delta_keV*1e-6*MN_GEV/(-t[:,None])*h
        return out
    return coefficients


def compile_irreducible(card,*,tree=False):
    """Verified named covariants -> five-current rank 0/1/2 coefficients.

    TA and TV are regular symmetric-polarization currents. They introduce
    Sigma21 and Delta21/Sigma22, with correlated trace/transition pieces.
    Regular contractions use a gated numerical leading-order matcher.
    General s-dependent dressing still requires new intrinsic-current matching.
    """
    from .irreducible_response import standard_coefficients
    named=tuple(t for t in card.terms if t.tensor in ('TA','TV'))
    if any(getattr(t,N+i).uses_s for t in named for N in ('proton','neutron') for i in ('','_imag')):
        raise NotImplementedError('s-dependent tensor current requires intrinsic-velocity matching')
    contacts=tuple(t for t in card.terms if t.contact or t.chart_direction is not None)
    if any(getattr(t,N+i).uses_s for t in contacts for N in ('proton','neutron') for i in ('','_imag')):
        raise NotImplementedError('General s dressing needs higher intrinsic-velocity nuclear currents')
    from .vector_matching import match_contact,coefficients as contact_coefficients
    import json
    reports=[match_contact(t.contact.model_dump_json() if t.contact else json.dumps({'chart_direction':t.chart_direction}),card.mass_GeV,card.reference_GeV,card.delta_keV) for t in contacts]
    legacy=card.model_copy(update={'terms':tuple(t for t in card.terms if t.tensor not in ('TA','TV') and not t.contact and t.chart_direction is None)})
    fn=compile_space_vector(legacy,tree=tree)
    def coefficients(t):
        t=np.atleast_1d(t);c=fn(t);x=-t/card.reference_GeV**2;h=MN_GEV/card.reference_GeV
        scalar=c[:,0]+x[:,None,None]/3*c[:,2]
        linear=c[:,3].copy()
        linear[:,10]+=h*c[:,1,0];linear[:,5]-=h*c[:,1,9];linear[:,13]+=h*c[:,1,6]
        out=standard_coefficients(scalar+linear)
        def add(key,value):out[key]=out.get(key,np.zeros((len(t),2),complex))+value
        for key,i in ((('M',2,2),0),(('S',2,3),9),(('O',2,2),6)):
            add(key,h*h*c[:,2,i])
        for term in named:
            g=card.coefficient_GeV_minus2*np.array([np.broadcast_to(term.value(N,x,0),x.shape) for N in ('proton','neutron')]).T
            if term.tensor=='TA':
                add(('S',0,1),h/3*g);add(('S',2,1),-h*g)
            else:
                add(('D',2,1),h/2*g);add(('S',2,2),h/2*g)
                delta=card.delta_keV*1e-6
                add(('M',0,0),-1j*delta/(6*card.reference_GeV)*g)
                add(('M',2,2),-1j*delta*MN_GEV**2/(2*card.reference_GeV*(-t[:,None]))*g)
        for term,report in zip(contacts,reports):
            g=card.coefficient_GeV_minus2*np.array([np.broadcast_to(term.value(N,x,0),x.shape) for N in ('proton','neutron')]).T
            for key,value in contact_coefficients(report,np.sqrt(-t),card.delta_keV*1e-6).items():add(key,value[:,None]*g)
        return out
    return coefficients


def nr_factors(q,reference):
    """q aligned with +z; rank-two Q is not replaced by its spin average."""
    R=np.array([[0,1,0],[-1,0,0],[0,0,0]])*q/reference
    return np.array([np.eye(3),R,np.diag([0.,0.,q*q/reference**2])])


def nr_spin_matrices(q,v):
    """Standard NR alphabet with spin-one generators, no rank-two completion."""
    from .amplitude_space import SIGMA
    S=-1j*EPSILON[0,1:,1:,1:];N=SIGMA/2
    q=np.asarray(q)/MN_GEV;v=np.asarray(v);k=np.kron
    sq=np.einsum('i,ijk->jk',q,S);sv=np.einsum('i,ijk->jk',v,S);sx=np.einsum('i,ijk->jk',np.cross(q,v),S)
    nq=np.einsum('i,ijk->jk',q,N);nv=np.einsum('i,ijk->jk',v,N);nx=np.einsum('i,ijk->jk',np.cross(q,v),N)
    eps=lambda a:sum(np.dot(np.cross(np.eye(3)[i],np.eye(3)[j]),a)*k(S[i],N[j]) for i in range(3) for j in range(3))
    return {1:k(np.eye(3),np.eye(2)),3:1j*k(np.eye(3),nx),4:sum(k(S[i],N[i]) for i in range(3)),5:1j*k(sx,np.eye(2)),
        6:k(sq,nq),7:k(np.eye(3),nv),8:k(sv,np.eye(2)),9:1j*eps(q),10:1j*k(np.eye(3),nq),11:1j*k(sq,np.eye(2)),
        12:eps(v),13:1j*k(sv,nq),14:1j*k(sq,nv),15:k(sq,nx)}


def matching_check(card,scaled=False):
    from .f_transitions import transition_qv
    rows=[]
    for scale in ((.04,.02) if scaled else (1.,)):
        c=card.model_copy(update={'delta_keV':card.delta_keV*scale**2});fn=compile_irreducible(c)
        for q0,v0 in product((.03,.11,.3) if scaled else (.005,.05,.15,.3,.45),(.0005,.002)):
            from .irreducible_response import matrices
            q,v=q0*scale,v0*scale;p=transition_qv(c.mass_GeV,q,v,c.delta_keV*1e-6);cc=fn([p.t]);basis=matrices([0,0,q],[v,0,0],1)
            for j,N in enumerate(('proton','neutron')):
                exact=c.matrix(p,N)/(4*c.mass_GeV*MN_GEV)
                leading=sum(value[0,j]*basis[key] for key,value in cc.items())
                error=float(np.linalg.norm(exact-leading)/max(np.linalg.norm(exact),1e-30))
                rows.append(dict(scale=scale,q=q,v=v,nucleon=N,relative_error=error))
    tol=1e-4 if scaled else .1;error=max(r['relative_error'] for r in rows)
    if error>tol:raise NotImplementedError(f'Vector full-spin NR remainder {error:.6g}>{tol}; cancellation/higher currents unresolved')
    return dict(status='passed_free_nucleon',maximum_relative_error=error,tolerance=tol,points=rows,nuclear_error_bound=False)


def factor_response(coefficients,q,W,nuclear_spin,reference):
    """Exact spin-1 trace for the restricted q-only I/R/Q nuclear-current set.

    Gram Tr(Da Db^dagger)/3 = [[1,0,x/3],[0,2x/3,0],[x/3,0,x^2/3]].
    Contract amplitudes before the trace. Includes I--Q interference, arbitrary
    p/n phases, and the traceless quadrupole Q-x*I/3. Does not replace Q by a
    constant nor borrow j=1/2 spin factors.
    """
    c=np.asarray(coefficients);x=(q/reference)**2
    h=np.stack([c[:,:,:,0]+c[:,:,:,1],c[:,:,:,0]-c[:,:,:,1]],axis=-1)
    G=np.zeros((len(q),3,3));G[:,0,0]=1;G[:,1,1]=2*x/3;G[:,2,2]=x*x/3;G[:,0,2]=G[:,2,0]=x/3
    def trace(op):return np.einsum('eab,eai,ebj->eij',G,h[:,:,op],h[:,:,op].conj()).real
    rM=trace(0);rL=q[:,None,None]**2/(4*MN_GEV**2)*trace(9);rT=trace(6)/8
    norm=4*np.pi/(2*nuclear_spin+1)
    a0=norm*np.sum(rM*W[:,0]+rL*W[:,1],axis=(1,2));a1=norm*np.sum(rT*W[:,2],axis=(1,2))
    if np.any(a0<0) or np.any(a1<0) or not np.isfinite(a0+a1).all():raise ArithmeticError('Invalid full vector nuclear response; no clipping')
    return a0,a1


def response(coefficients,q,W,nuclear_spin,reference):
    """Irreducible rank decomposition; preserves R--JA/JV interference.

    I and Q mix in rank zero; Q-xI/3 has trace norm 2x^2/9 and is orthogonal
    to both rank zero and rank one. R and JA/JV share the rank-one response.
    """
    from .complete_nuclear import response as standard
    c=np.asarray(coefficients);x=(q/reference)**2
    scalar=c[:,0]+x[:,None,None]/3*c[:,2]
    linear=np.zeros_like(scalar) if c.shape[1]==3 else c[:,3].copy()
    linear[:,10]+=MN_GEV/reference*c[:,1,0]
    linear[:,5]-=MN_GEV/reference*c[:,1,9]
    linear[:,13]+=MN_GEV/reference*c[:,1,6]
    s0,s1=standard(scalar,q,W,nuclear_spin,dm_spin=0)
    t0,t1=standard(c[:,2],q,W,nuclear_spin,dm_spin=0)
    r0,r1=standard(linear,q,W,nuclear_spin,dm_spin=1)
    return s0+2*x*x/9*t0+r0,s1+2*x*x/9*t1+r1


def rate(card,energy,bank,return_audit=False):
    from .f_nuclear import SPINS,velocity_moment
    from .external_o1 import nuclei
    from .physics import KEV_GEV,C_CMS,DAY_SECONDS,GEV2_CM2,vmin,eta,helm_squared
    from .irreducible_response import response as rank_response
    fn=compile_irreducible(card);e=np.asarray(energy,float)
    loop=any(x.kind=='scalar_pair_loop_t' for x in card.exchanges)
    ct=compile_irreducible(card,tree=True) if loop else None
    if e.ndim!=1 or np.any(e<1) or np.any(e>700) or not np.isfinite(e).all():raise ValueError('No recoil extrapolation')
    out=np.zeros(len(e));spin_ops=set();currents=set();maxcorrection=0.
    for iso in nuclei('Xe'):
        A=iso['A'];ma=iso['nuclear_mass_GeV'];J=SPINS.get(A,0.);q=np.sqrt(2*ma*e*KEV_GEV);c=fn(-q*q)
        if any(key[0]=='P' and key[2]!=key[1] and np.any(value) for key,value in c.items()):
            from .response_capability import MissingNuclearResponse
            raise MissingNuclearResponse('Phi-double-prime/M interference needs a consistent all-isotope nuclear bank; frozen hybrid cannot score it',backend='legacy_hybrid',spin=1)
        currents.update(key for key,value in c.items() if np.any(value))
        reverse={('S',1,0):4,('S',1,1):9,('S',1,2):6,('D',1,0):8,('M',1,1):11,('O',1,1):14}
        spin_ops.update(reverse[key] for key,value in c.items() if key in reverse and np.any(value))
        W=bank.tables(A,e).copy() if A in SPINS else np.zeros((len(e),8,2,2))
        charge=np.array([A,108-A]);W[:,0]=(2*J+1)/(16*np.pi)*helm_squared(q,A)[:,None,None]*np.outer(charge,charge)
        a0,a1=rank_response(c,q,W,J,1)
        if loop:
            base=ct(-q*q);remainder={key:c[key]-base.get(key,0) for key in c}
            l0,l1=rank_response(remainder,q,W,J,1);t0,t1=rank_response(base,q,W,J,1)
            a0-=l0;a1-=l1
            for full,treevalue in ((a0,t0),(a1,t1)):
                if np.any(full<0) or np.any((treevalue==0)&(full!=0)):raise NotImplementedError('Fixed-order vector loop cancellation unresolved')
                use=treevalue>0
                if use.any():maxcorrection=max(maxcorrection,float(np.max(abs(full[use]/treevalue[use]-1))))
            if maxcorrection>.3:raise NotImplementedError('Fixed-order vector loop rate correction exceeds 30%')
        vm=vmin(e,card.mass_GeV,ma,card.delta_keV)
        out+=iso['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*ma/(2*np.pi)*(a0*eta(vm,card.halo)+a1*velocity_moment(vm,card.halo))
    if np.any(out<0) or not np.isfinite(out).all():raise ArithmeticError('Invalid vector spectrum')
    audit=dict(version=VERSION,spin_DM=1,nuclear_bank_hash=bank.hash,nuclear_complete=False,
        vector_tensors=sorted({t.tensor for t in card.terms}),factorized_target_currents=[1,7,10],
        standard_spin_current_operators=sorted(spin_ops),irreducible_currents=sorted(currents),
        quadrupole_present=any(key[1]==2 for key in currents),maximum_loop_rate_correction=maxcorrection,
        assumptions=['restricted matched rank 0/1/2 five one-body currents including JA/JV/TA/TV','unchanged hybrid Helm/odd-Xe responses','no high-q nuclear-error certificate'])
    from .incoming_population import apply_population
    out=apply_population(card,out,audit)
    return (out,audit) if return_audit else out


def helicity_matrix(matrix,theta):
    from .partial_waves import _rotation
    # Columns: helicities +1,0,-1 in a Cartesian spin-one basis.
    U=np.array([[-1/np.sqrt(2),0,1/np.sqrt(2)],[-1j/np.sqrt(2),0,-1j/np.sqrt(2)],[0,1,0]],complex)
    co,si=np.cos(theta),np.sin(theta);Ry=np.array([[co,0,si],[0,1,0],[-si,0,co]])
    incoming=np.kron(U,_rotation(np.pi));outgoing=np.kron(Ry@U,_rotation(theta)@_rotation(np.pi))
    return outgoing.conj().T@matrix@incoming


def project(matrix,m,mb,n,w,jmax=4.5,order=32):
    from .amplitude_extensions import TransitionPoint
    p=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=0.)
    beta=np.sqrt(2*p.momentum/w*2*p.momentum_out/w)
    if beta<=0:raise ValueError('Closed vector partial-wave channel')
    mu=(.5,1.5,-.5,.5,-1.5,-.5);js=np.arange(.5,jmax+.1,1.)
    nodes,weights=np.polynomial.legendre.leggauss(order);out=np.zeros((len(js),6,6),complex)
    for z,weight in zip(nodes,weights):
        theta=np.arccos(z);M=helicity_matrix(matrix(p.model_copy(update={'cos_theta':float(z)})),theta)
        for a,J in enumerate(js):
            d=np.array([[wigner_half(J,mi,mf,theta) for mi in mu] for mf in mu])
            out[a]+=beta/(32*np.pi)*weight*d*M
    return out,beta


def unitarity_check(card):
    from .pole_partials import eligible
    if eligible(card,'vector'):
        from .unitarity_gate import audit,UnitarityPolicy
        return audit(card,'vector',UnitarityPolicy(energies_GeV=(.001,.01,.1),geometric_midpoints=False))
    from .amplitude_extensions import TransitionPoint
    m=card.mass_GeV;mb=m+card.delta_keV*1e-6;n=MN_GEV;rows=[];mu=(.5,1.5,-.5,.5,-1.5,-.5)
    for N,energy in product(('proton','neutron'),(.001,.01,.1)):
        w=max(m,mb)+n+energy
        for jmax in (4.5,8.5,12.5):
            a,beta=project(lambda p:card.matrix(p,N,tree=True),m,mb,n,w,jmax,32)
            b,_=project(lambda p:card.matrix(p,N,tree=True),m,mb,n,w,jmax,64)
            rev,_=project(lambda p:card.matrix(p,N,inverse=True,tree=True),mb,m,n,w,jmax,64)
            size=max(np.max(abs(b)),1e-30);quad=float(np.max(abs(a-b))/size)
            herm=float(np.max(abs(rev-b.conj().transpose(0,2,1)))/size);errors=[]
            for z in (-.83,-.21,.37,.91):
                theta=np.arccos(z);got=np.zeros((6,6),complex)
                for i,J in enumerate(np.arange(.5,jmax+.1,1.)):
                    d=np.array([[wigner_half(J,mi,mf,theta) for mi in mu] for mf in mu])
                    got+=16*np.pi/beta*(2*J+1)*b[i]*d
                p=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=z);exact=helicity_matrix(card.matrix(p,N,tree=True),theta)
                errors.append(float(np.linalg.norm(got-exact)/max(np.linalg.norm(exact),1e-30)))
            if quad<2e-8 and herm<2e-8 and max(errors)<2e-7:break
        else:raise ArithmeticError(f'Vector partial-wave convergence/inverse failed: {quad}, {herm}, {max(errors)}')
        rows.append(dict(nucleon=N,kinetic_GeV=energy,Jmax=jmax,bound=float(max(np.linalg.svd(x,compute_uv=False)[0] for x in b)),quadrature=quad,hermiticity=herm,reconstruction=max(errors)))
    return dict(points=rows,largest=max(r['bound'] for r in rows),full_s_matrix_certificate=False,
        scope='necessary finite-energy tree transition-block norm; longitudinal included; no UV/all-channel certificate',convention='S=1+2ia; sqrt(beta_in beta_out)/(32 pi)')
