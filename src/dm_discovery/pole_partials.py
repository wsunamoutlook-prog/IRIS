"""Resolved scalar t-pole partial waves, without changing the physical gate.

Small helicity indices allow stable Jacobi polynomials at large J. The exact
propagator is integrated through its Jacobi Cauchy moments, computed by backward
continued fractions (DLMF 18.2, 18.9). No angular Taylor expansion replaces it.
An analytic Chebyshev remainder bounds every omitted partial wave. Reduction
of registered finite numerators is checked against separate full-spin samples.
This is finite-precision numerics, not a new arbitrary-function grammar.
"""
from functools import lru_cache
import math
import numpy as np
from scipy.special import betaln

VERSION='jacobi-cauchy-scalar-poles-1'
MAX_J=4096


def eligible(card,family):
    if family not in ('scalar','fermion','vector') or not getattr(card,'exchanges',()):return False
    from .three_spin_poles import require_registered
    from .response_capability import MissingNuclearResponse
    try:require_registered(card)
    except MissingNuclearResponse:return False
    return True


def indices(row,col):
    """Match the project's d(row,col) convention, including negative helicities."""
    phase=1
    if row+col<0:row,col=-col,-row
    if row<col:
        phase=(-1)**int(round(row-col));row,col=col,row
    phase*=(-1)**int(round(row-col))
    return int(round(row-col)),int(round(row+col)),phase


@lru_cache(maxsize=96)
def recurrence(a,b,count):
    n=np.arange(count+2,dtype=float);s=2*n+a+b
    diag=np.zeros_like(n)
    np.divide(b*b-a*a,s*(s+2),out=diag,where=s!=0)
    off=np.zeros_like(n);k=n[1:];v=s[1:]
    off[1:]=2/v*np.sqrt(k*(k+a)*(k+b)*(k+a+b)/((v-1)*(v+1)))
    h0=math.exp((a+b+1)*math.log(2)+betaln(a+1,b+1))
    return diag,off,h0


def orthogonal_values(a,b,count,z):
    z=np.asarray(z);d,e,h0=recurrence(a,b,count)
    out=np.empty((count+1,)+z.shape);out[0]=1/math.sqrt(h0)
    if count:out[1]=(z-d[0])*out[0]/e[1]
    for n in range(1,count):out[n+1]=((z-d[n])*out[n]-e[n]*out[n-1])/e[n+1]
    return out


def wigner_values(js,row,col,z):
    js=np.asarray(js);z=np.asarray(z);a,b,phase=indices(row,col);minimum=(a+b)/2
    valid=js>=minimum;out=np.zeros((len(js),)+z.shape)
    if not np.any(valid):return out
    ns=np.rint(js[valid]-minimum).astype(int)
    polys=orthogonal_values(a,b,int(ns.max()),z)
    weight=np.power(1-z,a/2)*np.power(1+z,b/2)
    norm=np.sqrt(2/(2*js[valid]+1)).reshape((-1,)+(1,)*z.ndim)
    out[valid]=phase*norm*weight*polys[ns]
    return out


def cauchy(a,b,distance,slope,count,depth):
    """Integral w p_n/[distance+slope*(1-z)], n<=count; distance,slope>0.

    Backward minimal solution of the orthonormal Jacobi recurrence. Finite
    depth is checked by doubling; independent quadrature is a test reference.
    """
    if min(distance,slope)<=0 or depth<=count:raise ArithmeticError('Unresolved/open angular pole')
    zeta=1+distance/slope;d,e,h0=recurrence(a,b,depth)
    ratios=np.zeros(depth+2)
    for n in range(depth,0,-1):ratios[n]=e[n]/(zeta-d[n]-e[n+1]*ratios[n+1])
    out=np.empty(count+1);out[0]=math.sqrt(h0)/(slope*(zeta-d[0]-e[1]*ratios[1]))
    out[1:]=out[0]*np.cumprod(ratios[1:count+1])
    if not np.isfinite(out).all():raise ArithmeticError('Cauchy recurrence unresolved')
    return out


def multiply_z(values,a,b):
    d,e,_=recurrence(a,b,len(values));out=d[:len(values)]*values
    out[:-1]+=e[1:len(values)]*values[1:]
    out[1:]+=e[1:len(values)]*values[:-1]
    return out


def polynomial_moments(coefficients,a,b,moments,count):
    v0=moments;out=coefficients[0]*v0
    if len(coefficients)>1:
        v1=multiply_z(v0,a,b);out=out+coefficients[1]*v1
        for c in coefficients[2:]:
            v2=2*multiply_z(v1,a,b)-v0;out=out+c*v2;v0,v1=v1,v2
    return out[:count+1]


def angular_contract(family):
    from .spin_zero import scalar_helicity
    from .spin_one import helicity_matrix as vector_helicity
    from .partial_waves import helicity_matrix,HELICITY_DIFFERENCE
    if family=='fermion':return HELICITY_DIFFERENCE,helicity_matrix,0.
    if family=='scalar':return (-.5,.5),scalar_helicity,.5
    return (.5,1.5,-.5,.5,-1.5,-.5),vector_helicity,.5


def numerator_components(card,family,N,point,inverse=False):
    """Known finite numerator degrees, not fitted physical form factors.

    Each contact/pole piece is isolated by the typed card; a pole numerator is
    recovered by multiplying its exact denominator. Exactly equal masses are
    combined coherently. No near-degenerate poles are merged or residues dropped.
    """
    mu,rotate,_=angular_contract(family);field='blocks' if family=='fermion' else 'terms'
    terms=getattr(card,field)
    degree=max([getattr(t,n).degree for t in terms for n in ('proton','neutron','proton_imag','neutron_imag') if hasattr(t,n)]+[0])+8
    if degree>24:raise ArithmeticError('Finite angular numerator budget exceeded')
    pieces=[]
    if terms:pieces.append((None,card.model_copy(update={'exchanges':()})))
    pieces.extend((e.mass_GeV,card.model_copy(update={field:(),'exchanges':(e,)})) for e in card.exchanges)
    result=[]
    for mass,part in pieces:
        def value(z):
            p=point.model_copy(update={'cos_theta':float(z)})
            m=part.matrix(p,N) if family=='fermion' else part.matrix(p,N,inverse=inverse,tree=True)
            return rotate(m,np.arccos(z))*(1 if mass is None else mass*mass-p.t)
        count=2*(degree+1)
        z=np.cos(np.pi*(np.arange(count)+.5)/count)
        values=np.array([value(x) for x in z]);reduced=values.copy()
        if not np.isfinite(values).all():raise ArithmeticError('Nonfinite pole numerator')
        for f,mf in enumerate(mu):
            for i,mi in enumerate(mu):
                a,b,_=indices(mi,mf)
                reduced[:,f,i]/=((1-z)/2)**(a/2)*((1+z)/2)**(b/2)
        coeff=np.polynomial.chebyshev.chebfit(z,reduced.reshape(count,-1),degree).reshape(degree+1,len(mu),len(mu))
        # Independent, noninterpolation nodes; test full matrices, including
        # tiny/forbidden helicity entries without dividing them by roundoff.
        checks=np.r_[np.linspace(-.97,.97,17),-.9999,.9999]
        error=0.;scale=max(float(np.max(np.linalg.norm(values,axis=(1,2)))),1e-300)
        for x in checks:
            got=np.polynomial.chebyshev.chebval(x,coeff)
            for f,mf in enumerate(mu):
                for i,mi in enumerate(mu):
                    a,b,_=indices(mi,mf);got[f,i]*=((1-x)/2)**(a/2)*((1+x)/2)**(b/2)
            error=max(error,float(np.linalg.norm(got-value(x)))/scale)
        if error>2e-10:raise ArithmeticError(f'Finite helicity numerator reduction unresolved: {error}')
        result.append(dict(mass=mass,coeff=coeff,reduction_error=error,degree=degree))
    groups={}
    for part in result:
        groups.setdefault(part['mass'],[]).append(part)
    merged=[]
    for mass,parts in groups.items():
        shape=parts[0]['coeff'].shape
        # Compensated real/imaginary sums; exact signed cancellation is retained.
        coeff=np.array([complex(math.fsum(p['coeff'].ravel()[i].real for p in parts),
            math.fsum(p['coeff'].ravel()[i].imag for p in parts)) for i in range(np.prod(shape))]).reshape(shape)
        merged.append(dict(parts[0],coeff=coeff,reduction_error=max(p['reduction_error'] for p in parts)))
    return merged


def project_components(parts,point,family,jmax,depth_factor=1):
    mu,rotate,start=angular_contract(family);js=np.arange(start,jmax+.1,1.)
    beta=math.sqrt(2*point.momentum/point.sqrt_s*2*point.momentum_out/point.sqrt_s)
    if beta<=0:raise ArithmeticError('Unresolved open-channel flux')
    out=np.zeros((len(js),len(mu),len(mu)),complex);tail=np.zeros((len(mu),len(mu)));cache={}
    B=2*point.momentum*point.momentum_out;t0=point.model_copy(update={'cos_theta':1.}).t
    for part in parts:
        coeff=part['coeff'];degree=part['degree'];mass=part['mass'];distance=None if mass is None else mass*mass-t0
        if distance is not None and distance<=0:raise ArithmeticError('Angular pole intersects the physical interval')
        eta=None if mass is None else math.acosh(1+distance/B)
        for f,mf in enumerate(mu):
            for i,mi in enumerate(mu):
                a,b,phase=indices(mi,mf);minimum=(a+b)/2
                valid=js>=minimum;ns=np.rint(js[valid]-minimum).astype(int);count=int(ns.max());length=count+degree+1
                key=(a,b,mass,length)
                if key not in cache:
                    if mass is None:
                        moments=np.zeros(length+1);moments[0]=math.sqrt(recurrence(a,b,length)[2])
                    else:
                        depth=depth_factor*(length+max(32,math.ceil(20/max(eta,1e-15))))
                        if depth>30000:raise ArithmeticError('Cauchy recurrence depth budget exceeded')
                        moments=cauchy(a,b,distance,B,length,depth)
                    cache[key]=moments
                moment=polynomial_moments(coeff[:,f,i],a,b,cache[key],count)
                factor=phase*np.sqrt(2/(2*js[valid]+1))*2**(-(a+b)/2)
                out[valid,f,i]+=beta/(32*np.pi)*factor*moment[ns]
                if mass is not None:
                    L=math.floor(jmax-minimum-degree)
                    if L<0:tail[f,i]=np.inf;continue
                    # Uniform tail of exact propagator Chebyshev series.
                    denominator=math.sqrt(distance*(distance+2*B))*(-math.expm1(-eta))
                    tail[f,i]+=np.sum(abs(coeff[:,f,i]))*2*math.exp(-eta*(L+1))/denominator
    return out,beta,js,float(np.linalg.norm(tail)),beta/(16*np.pi)*float(np.linalg.norm(tail))


def reconstruct(partials,beta,js,mu,z):
    got=np.zeros((len(mu),len(mu)),complex)
    for f,mf in enumerate(mu):
        for i,mi in enumerate(mu):
            got[f,i]=16*np.pi/beta*np.sum((2*js+1)*partials[:,f,i]*wigner_values(js,mi,mf,z))
    return got


def reconstruction_error(partials,beta,js,mu,angles,exact):
    scale=max([float(np.linalg.norm(v)) for v in exact]+[1e-300]);errors=[]
    for z,v in zip(angles,exact):
        denom=max(float(np.linalg.norm(v)),1e-300)
        # Retain the original four pointwise-relative tests unchanged. New
        # exact endpoints may be symmetry zeros (e.g. elastic pseudoscalar).
        # At these added checks only, test an absolute error scaled by the
        # full angular amplitude; a relative error at zero is undefined.
        if z not in (-.83,-.21,.37,.91) and denom<=64*np.finfo(float).eps*scale:denom=scale
        errors.append(float(np.linalg.norm(reconstruct(partials,beta,js,mu,z)-v))/denom)
    return max(errors)


def resolved_point(card,family,N,energy,policy):
    from .unitarity_gate import GateFailure,is_transition,coupled_matrix
    from .amplitude_extensions import TransitionPoint
    from .physics import MN_GEV
    m=card.mass_GeV;mb=m+card.delta_keV*1e-6;w=max(m,mb)+MN_GEV+energy
    point=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=MN_GEV,sqrt_s=w,cos_theta=0.)
    reversepoint=point.model_copy(update={'m_chi':mb,'m_chi_out':m})
    transition=is_transition(card);mu,rotate,start=angular_contract(family)
    forward=numerator_components(card,family,N,point)
    backward=numerator_components(card,family,N,reversepoint,True) if transition else None
    B=2*point.momentum*point.momentum_out
    dmin=min(e.mass_GeV**2-point.model_copy(update={'cos_theta':1.}).t for e in card.exchanges)
    angles=sorted(set([-.83,-.21,.37,.91,-1.,1.,max(-1.,1-dmin/B),max(-1.,1-10*dmin/B)]))
    exact=[];rexact=[]
    for z in angles:
        p=point.model_copy(update={'cos_theta':z})
        value=card.matrix(p,N) if family=='fermion' else card.matrix(p,N,tree=True)
        exact.append(rotate(value,np.arccos(z)))
        if transition:
            p=reversepoint.model_copy(update={'cos_theta':z})
            value=card.matrix(p,N) if family=='fermion' else card.matrix(p,N,inverse=True,tree=True)
            rexact.append(rotate(value,np.arccos(z)))
    attempts=[]
    for budget in (j for j in (16,32,64,128,256,512,1024,2048,4096) if j<=MAX_J):
        jmax=budget+start
        fine,beta,js,tail,tail_wave=project_components(forward,point,family,jmax,2)
        size=max(float(np.max(abs(fine))),1e-300)
        # A rigorous all-J omitted-wave envelope must be small before costly
        # reconstruction; no guessed cutoff can produce an accepted point.
        if tail_wave>policy.reconstruction_rtol*size:
            attempts.append(dict(Jmax=jmax,tail_partial_bound=tail_wave,tail_relative=tail_wave/size));continue
        coarse,_,_,_,_=project_components(forward,point,family,jmax,1)
        quad=float(np.max(abs(fine-coarse))/size);reverse=None;rtail=0.;revrec=None
        if transition:
            reverse,rbeta,_,_,rtail=project_components(backward,reversepoint,family,jmax,2)
            revcoarse,_,_,_,_=project_components(backward,reversepoint,family,jmax,1)
            quad=max(quad,float(np.max(abs(reverse-revcoarse))/max(float(np.max(abs(reverse))),1e-300)))
        rec=reconstruction_error(fine,beta,js,mu,angles,exact)
        if transition:
            revrec=reconstruction_error(reverse,rbeta,js,mu,angles,rexact);rec=max(rec,revrec)
        herm=float(np.max(abs((reverse if transition else fine)-fine.conj().transpose(0,2,1)))/size)
        attempts.append(dict(Jmax=jmax,quadrature=quad,hermiticity=herm,reconstruction=rec,
            reverse_reconstruction=revrec,tail_partial_bound=max(tail_wave,rtail),tail_relative=max(tail_wave,rtail)/size))
        if quad<=policy.quadrature_rtol and rec<=policy.reconstruction_rtol and max(tail_wave,rtail)<=policy.reconstruction_rtol*size:break
    else:raise GateFailure('numerical_unresolved','pole_partial_wave_not_converged','Stable pole partial waves exceed the finite numerical budget',attempts=attempts,nucleon=N,kinetic_GeV=energy)
    if herm>policy.hermiticity_rtol:raise GateFailure('physical_rejection','inverse_channel_relation','Resolved pole amplitudes violate the inverse-channel relation',attempts=attempts,nucleon=N,kinetic_GeV=energy)
    values=[]
    for i in range(len(js)):
        block=coupled_matrix(fine[i],reverse[i] if transition else None)
        values.append(float(np.max(abs(np.linalg.eigvalsh((block+block.conj().T)/2)))))
    worst=int(np.argmax(values));bound=max(values[worst],max(tail_wave,rtail))
    return dict(nucleon=N,kinetic_GeV=energy,sqrt_s_GeV=w,J=float(js[worst]),bound=bound,
        **attempts[-1],channel_dimension=len(mu)*(2 if transition else 1),method=VERSION,
        numerator_reduction_error=max(p['reduction_error'] for p in forward+(backward or [])),
        attempts=attempts,tail_bound_scope='All omitted J, analytic propagator envelope times finite numerator; numerical polynomial reduction separately checked',
        checked_angles=angles)


def legacy_check(card,nucleon,energies):
    """Preserve earlier fermion audit nodes and schema using the resolved method."""
    from .unitarity_gate import UnitarityPolicy
    policy=UnitarityPolicy();rows=[]
    for energy in energies:
        r=resolved_point(card,'fermion',nucleon,energy,policy)
        rows.append(dict(r,max_abs_eigenvalue=r['bound'],quadrature_relative_error=r['quadrature'],
            hermiticity_relative_error=r['hermiticity'],reconstruction_relative_error=r['reconstruction'],
            status='within_tested_tree_bound' if r['bound']<=policy.limit else 'violates_tested_tree_bound'))
    return dict(points=rows,method=VERSION,full_s_matrix_certificate=False)
