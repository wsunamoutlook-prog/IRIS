"""On-shell transition kinematics and leading NR change of coordinates.

q points into the target. delta~v^2 and v_el^perp=v_inel^perp+delta*q/q^2.
This algebra precedes nuclear embedding; it is not an elastic-rate vmin patch.
References: Barello/Chang/Newby 1409.0536 Eqs. 5,10,13 and Table I.
"""
from types import SimpleNamespace
import numpy as np
from scipy.optimize import brentq
from .physics import MN_GEV
from .amplitude_extensions import TransitionPoint
from .partial_waves import helicity_matrix,HELICITY_DIFFERENCE,wigner_d,reconstruct


def _transition_root(difference, estimate, span, max_expansions=32):
    """Bracket the exact CM energy equation, retaining the old valid interval.

    The NR estimate is a starting coordinate, not a physical-domain bound.
    For positive external masses and q, the exact rationalized difference
    tends to -2q/+2q as z tends to -/+ infinity. Failure of this finite
    numerical search therefore must not be labelled a physical exclusion.
    """
    for expansion in range(max_expansions + 1):
        a, b = estimate - span, estimate + span
        fa, fb = difference(a), difference(b)
        if not np.isfinite([a, b, fa, fb]).all():
            raise ArithmeticError('transition_qv: nonfinite root bracket')
        if fa == 0:
            return a
        if fb == 0:
            return b
        if np.signbit(fa) != np.signbit(fb):
            try:
                # Same tolerance as the original solver. Only the bracket
                # may change; matching and unitarity gates are independent.
                return brentq(difference, a, b, xtol=1e-15)
            except (ValueError, RuntimeError) as error:
                raise ArithmeticError(
                    f'transition_qv: exact root solve failed in [{a}, {b}]'
                ) from error
        span *= 2
    raise ArithmeticError(
        f'transition_qv: root bracket unresolved after {max_expansions} '
        f'expansions; interval=[{a}, {b}], residuals=[{fa}, {fb}]'
    )


def transition_qv(m,q,v,delta):
    """Exact CM on-shell momenta in q-aligned axes; v is transverse p/mu.

    Rationalized energy differences avoid subtracting two TeV energies.
    The q-perpendicular velocity coincides with v_inel at the retained NR order.
    """
    if not np.isfinite([m,q,v,delta]).all():
        raise ValueError('Transition coordinates require finite masses, momentum and velocity')
    if q<=0:raise ValueError('A transition q-aligned chart requires q>0')
    if m<=0 or m+delta<=0:raise ValueError('Transition external masses must be positive')
    n=MN_GEV;mb=m+delta;mu=m*n/(m+n);x=mu*v
    def energies(z):return np.hypot(m,np.hypot(x,z)),np.hypot(mb,np.hypot(x,z-q)),np.hypot(n,np.hypot(x,z)),np.hypot(n,np.hypot(x,z-q))
    def difference(z):
        ei,ef,ni,nf=energies(z);D=2*z*q-q*q
        return (D-delta*(2*m+delta))/(ei+ef)+D/(ni+nf)
    estimate=q/2+mu*delta/q;span=abs(estimate)+q+abs(delta)+1
    z=_transition_root(difference,estimate,span)
    ei,ef,ni,nf=energies(z);de=-(2*z*q-q*q)/(ni+nf)
    vectors=np.array([[ei,x,0,z],[ni,-x,0,-z],[ef,x,0,z-q],[nf,-x,0,q-z]])
    return SimpleNamespace(m_chi=m,m_chi_out=mb,m_target=n,s=(ei+ni)**2,t=de*de-q*q,
                           energy_residual=difference(z),vectors=lambda:vectors)


def inelastic_coefficients(c,q2,delta):
    """Exact polynomial change for the standard <=linear-velocity NR alphabet.

    c array (...,15,2), project q convention. Multiplying O7/O8/etc by a real
    coefficient generally induces imaginary coefficients in the inelastic basis.
    The conjugate reverse transition supplies Hermiticity.
    """
    c=np.asarray(c,complex);out=c.copy();a=delta*MN_GEV/np.asarray(q2)
    if np.any(np.asarray(q2)<=0):raise ValueError('Transition coordinates require q^2>0')
    out[...,9,:]+=-1j*a[...,None]*c[...,6,:]   # O7 -> O10
    out[...,10,:]+=-1j*a[...,None]*c[...,7,:] # O8 -> O11
    out[...,8,:]+=-1j*a[...,None]*c[...,11,:] # O12 -> O9
    out[...,5,:]+=1j*a[...,None]*(c[...,12,:]+c[...,13,:])
    return out


def project_transition(matrix,m,mb,n,w,j_max=8,quadrature=32):
    if not isinstance(j_max,int) or not 0<=j_max<=16 or not isinstance(quadrature,int) or not 8<=quadrature<=512:
        raise ValueError('Finite transition projection budget required: J<=16, 8<=quadrature<=512')
    k=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=0.)
    beta=np.sqrt((2*k.momentum/w)*(2*k.momentum_out/w));result=np.zeros((j_max+1,4,4),complex)
    if beta<=0:raise ValueError('Partial waves require both transition channels open')
    nodes,weights=np.polynomial.legendre.leggauss(quadrature)
    for z,weight in zip(nodes,weights):
        point=k.model_copy(update={'cos_theta':float(z)});theta=np.arccos(z);M=helicity_matrix(matrix(point),theta)
        if not np.isfinite(M).all():raise ArithmeticError('Nonfinite transition partial wave')
        for J in range(j_max+1):
            for f,muf in enumerate(HELICITY_DIFFERENCE):
                for i,mui in enumerate(HELICITY_DIFFERENCE):
                    result[J,f,i]+=beta/(32*np.pi)*weight*wigner_d(J,mui,muf,theta)*M[f,i]
    return result,beta


def transition_check(matrix,m,mb,n,kinetics=(.001,.01,.1),j_max=8,quadrature=32):
    rows=[]
    for kinetic in kinetics:
        w=max(m,mb)+n+kinetic
        coarse,beta=project_transition(matrix,m,mb,n,w,j_max,quadrature)
        fine,_=project_transition(matrix,m,mb,n,w,j_max,2*quadrature)
        reverse,_=project_transition(matrix,mb,m,n,w,j_max,2*quadrature)
        size=max(float(np.max(abs(fine))),1e-15)
        integration=float(np.max(abs(coarse-fine))/size)
        conjugation=float(np.max(abs(reverse-fine.conj().transpose(0,2,1)))/size)
        errors=[]
        for z in (-.83,-.21,.37,.91):
            k=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=z)
            exact=helicity_matrix(matrix(k),np.arccos(z));got=reconstruct(fine,np.arccos(z),beta)
            errors.append(float(np.linalg.norm(got-exact)/max(np.linalg.norm(exact),1e-15)))
        bound=float(max(np.linalg.svd(a,compute_uv=False)[0] for a in fine))
        converged=max(integration,conjugation)<2e-8 and max(errors)<2e-7
        rows.append(dict(kinetic_GeV=kinetic,sqrt_s_GeV=w,max_abs_eigenvalue=bound,
                         quadrature_relative_error=integration,hermiticity_relative_error=conjugation,reconstruction_relative_error=max(errors),
                         status='numerical_unresolved' if not converged else 'within_tested_tree_bound' if bound<=.5 else 'violates_tested_tree_bound'))
    return dict(points=rows,j_max=j_max,full_s_matrix_certificate=False,
                convention='sqrt(beta_a beta_b)/(32pi); singular norm of transition block; omitted diagonal/channels not certified')


def elastic_check_refined(matrix,m,n,momenta):
    """New F evaluator refinement without modifying the frozen legacy helper."""
    from .partial_waves import tree_elastic_check
    attempts=[]
    for J in (8,12,16):
        if J<=12:checked=tree_elastic_check(matrix,m,n,list(momenta),j_max=J,quadrature=32)
        else:
            kinetics=[p*p/(np.hypot(m,p)+m)+p*p/(np.hypot(n,p)+n) for p in momenta]
            checked=transition_check(matrix,m,m,n,kinetics=kinetics,j_max=J)
            for row,p in zip(checked['points'],momenta):row['momentum_GeV']=p
        attempts.append(dict(j_max=J,points=checked['points']))
        if not any(r['status']=='numerical_unresolved' for r in checked['points']):break
    return dict(checked,angular_refinement=attempts)


def transition_audit(card):
    from .amplitude_space import chart
    m=card.mass_GeV;mb=m+card.delta_keV*1e-6;n=MN_GEV;checks=[];waves={};active=set()
    for nucleon in ('proton','neutron'):
        for kinetic,z in ((.001,-.4),(.01,.3),(.02,1.),(.02,-1.)):
            k=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=max(m,mb)+n+kinetic,cos_theta=z)
            mat=card.matrix(k,nucleon);v=k.vectors()
            rev=SimpleNamespace(m_chi=mb,m_chi_out=m,m_target=n,s=k.s,t=k.t,vectors=lambda:v[[2,3,0,1]])
            err=float(np.linalg.norm(card.matrix(rev,nucleon)-mat.conj().T)/max(np.linalg.norm(mat),1e-30))
            if err>1e-8:raise ValueError('Transition inverse-channel Hermiticity failed')
            # A direct-F proposal already specifies its coefficients exactly.
            # Inverting an ill-conditioned chart discards known support even
            # though the forward amplitude is perfectly finite. Regular/pole
            # proposals still use their declared representation conversion.
            projection=card.f_vector(k,nucleon)
            if projection['F'] is not None:
                f=projection['F'];active.update(np.where(abs(f)>max(np.max(abs(f))*1e-9,1e-30))[0].tolist())
                reconstruction=float(np.linalg.norm(chart(k)@f-mat.ravel())/max(np.linalg.norm(mat),1e-30))
                if reconstruction>1e-8:raise ArithmeticError('Transition F reconstruction failed')
                projection=dict(projection,relative_error=reconstruction)
            checks.append(dict(nucleon=nucleon,hermiticity_error=err,chart_status=projection['status'],reconstruction_error=projection['relative_error']))
        from .pole_partials import eligible,legacy_check
        if eligible(card,'fermion'):
            waves[nucleon]=legacy_check(card,nucleon,(.001,.01,.1))
            continue
        attempts=[]
        for J in (8,12,16):
            checked=transition_check(lambda k:card.matrix(k,nucleon),m,mb,n,j_max=J)
            attempts.append(checked)
            if not any(r['status']=='numerical_unresolved' for r in checked['points']):break
        waves[nucleon]=dict(checked,angular_refinement=[dict(j_max=r['j_max'],points=r['points']) for r in attempts])
    states=[p['status'] for w in waves.values() for p in w['points']]
    status='numerical_unresolved' if 'numerical_unresolved' in states else 'physical_rejection' if 'violates_tested_tree_bound' in states else 'passed_finite_domain'
    from .f_loops import loop_checks
    return dict(status=status,spin_checks=checks,partial_waves=waves,active_chart_directions=sorted(active),
                full_s_matrix_certificate=False,P_C_CP_imposed=False,cut_checks=loop_checks(card),scope=f'{card.species} transition block, finite energies, exact kinematics')
