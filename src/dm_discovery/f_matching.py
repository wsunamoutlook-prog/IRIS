"""Spin-resolved leading homogeneous NR matching, with explicit residual gates.

Generic NR Pauli basis has 16 directions, not the often truncated 14-operator
one-body response library. This numerical matching is NOT a symbolic identity
certificate. Independent exact spinors, extrapolation and off-grid residuals
must pass. Higher-velocity nuclear currents are never discarded silently.
"""
from functools import lru_cache
from types import SimpleNamespace
import numpy as np
from .amplitude_space import SIGMA, ContactTerm
from .f_grammar import FBlock, Expression
from .physics import MN_GEV

OPS=(1,3,4,5,6,7,8,9,10,11,12,13,14,15,101,102)
ORDER={1:0,3:2,4:0,5:2,6:2,7:1,8:1,9:1,10:1,11:1,12:1,13:2,14:2,15:3,101:2,102:3}


def nr_matrices(q,v):
    q=np.asarray(q)/MN_GEV;v=np.asarray(v);S=SIGMA/2;eye=np.eye(2)
    cq=np.einsum('i,ijk->jk',q,S);cv=np.einsum('i,ijk->jk',v,S);cx=np.einsum('i,ijk->jk',np.cross(q,v),S)
    k=np.kron
    # q points into the target. O12 = S_chi.(S_N x v), O15=-(S_chi.q)((S_N x v).q).
    eps=lambda a:sum(np.dot(np.cross(np.eye(3)[i],np.eye(3)[j]),a)*k(S[i],S[j]) for i in range(3) for j in range(3))
    return {1:k(eye,eye),3:1j*k(eye,cx),4:sum(k(s,s) for s in S),5:1j*k(cx,eye),
            6:k(cq,cq),7:k(eye,cv),8:k(cv,eye),9:1j*eps(q),10:1j*k(eye,cq),11:1j*k(cq,eye),
            12:eps(v),13:1j*k(cv,cq),14:1j*k(cq,cv),15:k(cq,cx),
            101:k(cv,cv),102:1j*(k(cv,cx)+k(cx,cv))}


def point_qv(m,q,v):
    mu=m*MN_GEV/(m+MN_GEV);xx=mu*v;z=q/2;p=np.hypot(xx,z)
    E,e=np.hypot(m,p),np.hypot(MN_GEV,p)
    vec=np.array([[E,xx,0,z],[e,-xx,0,-z],[E,xx,0,-z],[e,-xx,0,z]])
    return SimpleNamespace(m_chi=m,m_target=MN_GEV,s=(E+e)**2,t=-q*q,vectors=lambda:vec)


def matrix_nr(c,q,v):
    matrices=nr_matrices([0,0,q],[v,0,0])
    return sum(value*matrices[op] for op,value in c.items())


@lru_cache(maxsize=512)
def match_block(encoded,m,reference):
    b=FBlock.model_validate_json(encoded)
    # F coefficients are factored outside the spin match, not fitted to data here.
    sample=[(.5,.4),(.7,1.1),(1.3,.8),(1.7,1.6),(1.,2.),(2.,.6)]
    def exact(a,r,eps):return b.spin_matrix(point_qv(m,MN_GEV*a*eps,r*eps),reference)/(4*m*MN_GEV)
    n1=np.linalg.norm(exact(1.,.8,.004));n2=np.linalg.norm(exact(1.,.8,.002))
    if min(n1,n2)<1e-24:raise NotImplementedError('Zero/on-shell-null covariant needs exact quotient, not a numerical zero match')
    d=int(round(np.log2(n1/n2)))
    if d not in range(5) or abs(np.log2(n1/n2)-d)>5e-3:raise NotImplementedError('No stable leading homogeneous order <=4')
    labels=[(op,a,bp) for op in OPS for a in range(3) for bp in range(3) if ORDER[op]+2*(a+bp)==d]
    columns=[];target=[];extrap=[]
    for a,r in sample:
        mats=nr_matrices([0,0,MN_GEV*a],[r,0,0])
        columns.append(np.column_stack([(mats[op]*a**(2*qa)*r**(2*va)).ravel() for op,qa,va in labels]))
        values=[exact(a,r,eps)/eps**d for eps in (.004,.002,.001)]
        v1=(4*values[1]-values[0])/3;v2=(4*values[2]-values[1])/3
        target.append(v2.ravel());extrap.append(np.linalg.norm(v2-v1)/max(np.linalg.norm(v2),1e-30))
    X=np.concatenate(columns);Y=np.concatenate(target);norm=np.linalg.norm(X,axis=0)
    if not len(norm) or np.any(norm==0):raise NotImplementedError('Degenerate NR matching coordinates')
    # Real Hermitian NR coefficients: fit real/imaginary entries simultaneously.
    A=np.vstack([X.real,X.imag])/norm;y=np.r_[Y.real,Y.imag]
    coeff,_,rank,_=np.linalg.lstsq(A,y,rcond=1e-12);coeff/=norm
    if rank!=len(labels):raise NotImplementedError('Redundant homogeneous NR coordinates require quotient')
    residual=float(np.linalg.norm(X@coeff-Y)/np.linalg.norm(Y))
    if residual>2e-5 or max(extrap)>2e-5:raise NotImplementedError('NR match/extrapolation unresolved')
    # Numerical coefficient detection is relative to reconstructed column size;
    # retain an explicit omission norm and validate the pruned full matrix.
    importance=abs(coeff)*norm;keep=importance>max(importance)*1e-8
    kept=coeff*keep
    omission=float(np.linalg.norm(X@(coeff-kept))/np.linalg.norm(Y))
    if omission>1e-7:raise ArithmeticError('NR omission budget exceeded')
    checks=[]
    for a,r in ((.83,.53),(1.43,1.27)):
        eps=.0007;q=MN_GEV*a*eps;v=r*eps
        mats=nr_matrices([0,0,q],[v,0,0])
        got=sum(c*mats[op]*(q/MN_GEV)**(2*qa)*v**(2*va) for c,(op,qa,va) in zip(kept,labels))
        ex=exact(a,r,eps);checks.append(float(np.linalg.norm(got-ex)/np.linalg.norm(ex)))
    if max(checks)>3e-5:raise NotImplementedError('Independent matching point failed')
    return dict(order=d,terms=[dict(operator=op,q2_power=qa,v2_power=va,coefficient=float(c)) for c,(op,qa,va) in zip(kept,labels) if c],
                fit_residual=residual,extrapolation_error=max(extrap),omission_norm=omission,off_grid_errors=checks,
                classification='numerically_verified_leading_homogeneous_match_not_symbolic_certificate')


def block_match(block,m,reference=1.):
    bare=block.model_copy(update={'proton':Expression(op='constant',value=1.),'neutron':Expression(op='constant',value=1.)})
    return match_block(bare.model_dump_json(),m,reference)


def term(name):
    return ContactTerm(left=name[0],right=name[1],pairs=((0,1),) if name in ('VV','VA','AV','AA') else ((0,2),(1,3)) if name=='TT' else ())


def components(card):
    """Return regular spin blocks and pn coefficient functions of spacelike t."""
    out=[]
    for b in card.blocks:
        if b.proton.uses_s or b.neutron.uses_s:raise NotImplementedError('s-dependent coefficients need velocity/internal-nuclear matching; no threshold substitution')
        if card.species!='Dirac':raise NotImplementedError('Majorana nuclear matching not yet certified by this compiler')
        def fn(t,b=b):
            x=-np.asarray(t)/card.reference_GeV**2
            return np.array([np.broadcast_to(b.proton.evaluate(x),x.shape),np.broadcast_to(b.neutron.evaluate(x),x.shape)]).T*card.coefficient_GeV_minus2
        out.append((b,fn))
    for e in card.exchanges:
        phase=1j*np.sign(card.delta_keV) if card.species=='MajoranaTransition' else 1.
        pairs=('VV','VA','AV','AA') if e.kind=='vector' else ('SS','SP','PS','PP')
        for j,name in enumerate(pairs):
            a,b=divmod(j,2);weights=phase*np.array([e.chi[a]*getattr(e,n)[b] for n in ('proton','neutron')])
            if np.any(weights):
                def fn(t,e=e,w=weights):
                    t=np.asarray(t);correction=np.array([e.correction(z) for z in t.ravel()]).reshape(t.shape)
                    return correction[...,None]*w/(e.mass_GeV**2-t[...,None])
                out.append((FBlock(contact=term(name)),fn))
        if e.kind=='vector':
            # Exact unequal-mass Ward contractions, q delivered into the target:
            # q.J_chi,V=-delta*S, q.J_chi,A=i*(m_a+m_b)*P,
            # q.J_N,V=0, q.J_N,A=-2i*mN*P, with P=i gamma5.
            delta=card.delta_keV*1e-6
            weights=phase*np.array([-2*(2*card.mass_GeV+delta)*MN_GEV*e.chi[1]*getattr(e,n)[1]/e.mass_GeV**2 for n in ('proton','neutron')])
            if np.any(weights):out.append((FBlock(contact=term('PP')),lambda t,e=e,w=weights:w/(e.mass_GeV**2-np.asarray(t)[...,None])))
            weights=phase*np.array([-2j*delta*MN_GEV*e.chi[0]*getattr(e,n)[1]/e.mass_GeV**2 for n in ('proton','neutron')])
            if np.any(weights):out.append((FBlock(contact=term('SP')),lambda t,e=e,w=weights:w/(e.mass_GeV**2-np.asarray(t)[...,None])))
    return out


def compile_nr(card):
    items=[];reports=[]
    for b,f in components(card):
        report=block_match(b,card.mass_GeV,card.reference_GeV);reports.append(report)
        if any(t['operator'] in (101,102) or t['v2_power'] for t in report['terms']):
            raise NotImplementedError('Leading amplitude needs higher-velocity nuclear currents (U_vv/U_vcross or v^2 coefficient); not O1')
        if card.delta_keV:
            # Kinematic shifts alone do not reproduce every derivative covariant:
            # explicit delta terms can survive at the same homogeneous order.
            # Reject those unless the exact unequal-mass check also passes.
            transition_block_check(b.model_dump_json(),card.mass_GeV,card.reference_GeV,card.delta_keV)
        items.append((report,f))
    def coefficients(t):
        t=np.atleast_1d(np.asarray(t,float));out=np.zeros((len(t),15,2),complex)
        for report,f in items:
            coupling=f(t)
            for term in report['terms']:
                out[:,term['operator']-1]+=term['coefficient']*((-t)/MN_GEV**2)[:,None]**term['q2_power']*coupling
        if card.delta_keV:
            from .f_transitions import inelastic_coefficients
            return inelastic_coefficients(out,-t,card.delta_keV*1e-6)
        if np.max(abs(out.imag))>1e-12*max(np.max(abs(out)),1e-30):raise NotImplementedError('Unregistered absorptive elastic NR coefficients')
        return out.real
    return coefficients,reports


@lru_cache(maxsize=512)
def transition_block_check(encoded,m,reference,delta_keV):
    from .f_transitions import transition_qv,inelastic_coefficients
    block=FBlock.model_validate_json(encoded);report=block_match(block,m,reference);errors=[]
    for scale in (.04,.02):
        delta=delta_keV*1e-6*scale**2
        for q0,v0 in ((.03,.001),(.3,.02),(.11,.007)):
            q=q0*scale;v=v0*scale;c=np.zeros((1,15,2),complex)
            for term in report['terms']:
                c[0,term['operator']-1]=term['coefficient']*(q/MN_GEV)**(2*term['q2_power'])
            shifted=inelastic_coefficients(c,np.array([q*q]),delta)[0,:,0]
            got=matrix_nr({op:shifted[op-1] for op in OPS if op<=15},q,v)
            point=transition_qv(m,q,v,delta);exact=block.spin_matrix(point,reference)/(4*m*MN_GEV)
            error=float(np.linalg.norm(got-exact)/max(np.linalg.norm(exact),1e-30));errors.append(error)
    if max(errors)>1e-4:raise NotImplementedError(f'Unequal-mass leading match has extra delta structures: relative residual {max(errors):.6g}; explicit transition jet required')
    return dict(status='passed_scaled_transition_match',maximum_error=max(errors),tolerance=1e-4,delta_counting='delta~v^2')


def matching_audit(card,coefficients):
    """Combined amplitude check catches cancellations exposed by leading matching.

    This is a free-nucleon truncation diagnostic, not a bound on nuclear currents.
    q through .45 GeV spans the declared Xe energy window. Predeclared 10% norm
    tolerance is appropriate only to a conditional leading-order recast.
    """
    rows=[]
    for q in (.005,.05,.15,.30,.45):
        for v in (.0005,.002):
            if card.delta_keV:
                from .f_transitions import transition_qv
                p=transition_qv(card.mass_GeV,q,v,card.delta_keV*1e-6)
            else:p=point_qv(card.mass_GeV,q,v)
            c=coefficients([-q*q])[0]
            for n,name in enumerate(('proton','neutron')):
                ex=card.matrix(p,name)/(4*card.mass_GeV*MN_GEV)
                nr=matrix_nr({op:c[op-1,n] for op in OPS if op<=15},q,v)
                norm=np.linalg.norm(ex);error=np.linalg.norm(ex-nr)/max(norm,1e-30)
                rows.append(dict(q=q,v=v,nucleon=name,relative_error=float(error),exact_norm=float(norm)))
    maximum=max(r['relative_error'] for r in rows)
    if maximum>.10:raise NotImplementedError(f'Combined leading-NR remainder {maximum:.6g} exceeds predeclared .10; cancellation/higher orders need explicit matching')
    return dict(status='passed_free_nucleon_truncation_test',maximum_relative_error=maximum,relative_tolerance=.10,points=rows,
                not_a_nuclear_error_bound=True)
