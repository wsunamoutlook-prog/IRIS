"""Amplitude-first massive scalar--nucleon scattering, including transitions.

Four generic covariants, no P/C/CP projection. Complex/distinguishable scalar
species only: no automatic real-scalar crossing restriction. The scored subset
uses leading one-body O1/O7/O10; cancellations exposing O3 or higher currents
are blocked by the full-matrix remainder check, not assigned a zero rate.
"""
from math import factorial, sqrt
from typing import Literal
import numpy as np
from pydantic import Field, model_validator
from .schemas import Strict, Halo, digest
from .amplitude_space import GAMMA, G5, METRIC, spinors, current, SIGMA
from .amplitude_extensions import TransitionPoint
from .f_grammar import Expression, ONE
from .f_transitions import transition_qv, inelastic_coefficients
from .f_matching import point_qv
from .physics import MN_GEV

VERSION = 'scalar-amplitude-1.0.0'


def scalar_chart(point):
    p1,p2,p3,p4=point.vectors()
    mass_sum=point.m_chi+getattr(point,'m_chi_out',point.m_chi)
    slash=np.einsum('m,mij->ij',METRIC*(p1+p3),GAMMA)
    ni,no=spinors(p2,point.m_target),spinors(p4,point.m_target)
    return np.column_stack([current(no,g,ni).ravel() for g in
        (mass_sum*np.eye(4),mass_sum*1j*G5,slash,slash@G5)])


class ScalarBlock(Strict):
    direction: Literal['S','P','V','A']
    proton: Expression=ONE
    neutron: Expression=ONE


class ScalarCandidate(Strict):
    name: str
    species: Literal['distinguishable_scalar']='distinguishable_scalar'
    mass_GeV: float=Field(ge=500,le=5000)
    delta_keV: float=Field(ge=-400,le=400,default=0.)
    reference_GeV: float=Field(gt=0,default=.25)
    coefficient_GeV_minus2: float=Field(gt=0,default=1e-6)
    blocks: tuple[ScalarBlock,...]=Field(min_length=1,max_length=16)
    halo: Halo=Field(default_factory=Halo)
    max_degree: int=Field(ge=0,le=8,default=4)

    @model_validator(mode='after')
    def valid(self):
        if any(max(b.proton.degree,b.neutron.degree)>self.max_degree for b in self.blocks):
            raise ValueError('Finite scalar expression degree exceeded')
        return self

    @property
    def identity(self):return digest(self.model_dump(mode='json'))

    def f_vector(self,point,nucleon='proton'):
        if nucleon not in ('proton','neutron'):raise ValueError('Unknown nucleon')
        mbar=(point.m_chi+getattr(point,'m_chi_out',point.m_chi))/2
        x=-point.t/self.reference_GeV**2;y=(point.s-(mbar+point.m_target)**2)/self.reference_GeV**2
        out=np.zeros(4,complex)
        for b in self.blocks:out['SPVA'.index(b.direction)]+=self.coefficient_GeV_minus2*getattr(b,nucleon).evaluate(x,y)
        return out

    def matrix(self,point,nucleon='proton'):
        out=(scalar_chart(point)@self.f_vector(point,nucleon)).reshape(2,2)
        if not np.isfinite(out).all():raise ArithmeticError('Nonfinite scalar amplitude')
        return out


def compile_scalar(card):
    """Analytic leading coefficients for M/(4*m_in*mN), delta counted O(v^2).

    S,V -> O1; P -> -O10; A -> -2 O7, in q-into-target convention.
    The A transition also contains +2i delta*mN/q^2 O10. This term is
    required by the full unequal-mass amplitude and inverse-channel relation.
    Corrections O(delta/m) and O(v^2,q^2/mN^2) are explicitly truncated/tested.
    """
    if any(b.proton.uses_s or b.neutron.uses_s for b in card.blocks):
        raise NotImplementedError('Scalar s-dependent nuclear currents not implemented')
    def coefficients(t):
        t=np.atleast_1d(np.asarray(t,float));x=-t/card.reference_GeV**2
        out=np.zeros((len(t),15,2),complex)
        for b in card.blocks:
            pn=np.array([np.broadcast_to(getattr(b,n).evaluate(x),x.shape) for n in ('proton','neutron')]).T*card.coefficient_GeV_minus2
            if b.direction in ('S','V'):out[:,0]+=pn
            elif b.direction=='P':out[:,9]-=pn
            else:out[:,6]-=2*pn
        return inelastic_coefficients(out,-t,card.delta_keV*1e-6) if card.delta_keV else out
    return coefficients


def scalar_nr_matrix(c,q,v):
    return c[0]*np.eye(2)+c[6]*v*SIGMA[0]/2+c[9]*1j*q/MN_GEV*SIGMA[2]/2


def scalar_matching_audit(card,*,scaled=False):
    rows=[];m=card.mass_GeV
    scales=(.04,.02) if scaled else (1.,)
    for scale in scales:
        cc=card.model_copy(update={'delta_keV':card.delta_keV*scale**2});coef=compile_scalar(cc)
        for q0 in ((.03,.11,.3) if scaled else (.005,.05,.15,.30,.45)):
            for v0 in ((.001,.007) if scaled else (.0005,.002)):
                q,v=q0*scale,v0*scale
                p=transition_qv(m,q,v,cc.delta_keV*1e-6) if cc.delta_keV else point_qv(m,q,v)
                # Preserve physical t, including q0 transfer; its effect on F is
                # not mistaken for a matching failure of the spin structure.
                c=coef([p.t])[0]
                for j,n in enumerate(('proton','neutron')):
                    ex=cc.matrix(p,n)/(4*m*MN_GEV);nr=scalar_nr_matrix(c[:,j],q,v)
                    norm=np.linalg.norm(ex);err=float(np.linalg.norm(ex-nr)/max(norm,1e-30))
                    rows.append(dict(scale=scale,q=q,v=v,nucleon=n,relative_error=err,exact_norm=float(norm)))
    maximum=max(r['relative_error'] for r in rows);tol=1e-4 if scaled else .10
    if maximum>tol:raise NotImplementedError(f'Scalar NR remainder {maximum:.6g}>{tol}; cancellation/higher current unsupported')
    return dict(status='passed',maximum_relative_error=maximum,tolerance=tol,points=rows,
                analytic_leading_rule=True,numerical_full_matrix_check=True,nuclear_error_bound=False)


def wigner_half(j,row,col,theta):
    if abs(row)>j or abs(col)>j:return 0.
    ints=[j+col,j-col,j+row,j-row]
    if any(abs(v-round(v))>1e-12 or v<0 for v in ints):raise ValueError('Invalid half-integer angular momenta')
    a,b,c,d=map(lambda v:int(round(v)),ints)
    pref=sqrt(factorial(a)*factorial(b)*factorial(c)*factorial(d))
    co,si=np.cos(theta/2),np.sin(theta/2);value=0.
    for k in range(max(0,int(round(col-row))),min(a,d)+1):
        value+=(-1)**int(round(row-col+k))*pref*co**int(round(2*j+col-row-2*k))*si**int(round(row-col+2*k))/(factorial(a-k)*factorial(k)*factorial(int(round(row-col+k)))*factorial(d-k))
    return value


def scalar_helicity(matrix,theta):
    from .partial_waves import _rotation
    return (_rotation(theta)@_rotation(np.pi)).T.conj()@matrix@_rotation(np.pi)


def project_scalar(matrix,m,mb,n,w,j_max=8.5,order=32):
    if j_max not in (4.5,8.5,12.5) or order not in (16,32,64,128):raise ValueError('Finite scalar partial-wave budget exceeded')
    k=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=0.)
    beta=np.sqrt(2*k.momentum/w*2*k.momentum_out/w)
    if beta<=0:raise ValueError('Closed channel for scalar partial waves')
    js=np.arange(.5,j_max+.1,1.);out=np.zeros((len(js),2,2),complex);mu=(-.5,.5)
    nodes,weights=np.polynomial.legendre.leggauss(order)
    for z,weight in zip(nodes,weights):
        theta=np.arccos(z);M=scalar_helicity(matrix(k.model_copy(update={'cos_theta':float(z)})),theta)
        for a,J in enumerate(js):
            for f,mf in enumerate(mu):
                for i,mi in enumerate(mu):out[a,f,i]+=beta/(32*np.pi)*weight*wigner_half(J,mi,mf,theta)*M[f,i]
    return out,beta


def scalar_unitarity(card,kinetics=(.001,.01,.1)):
    m=card.mass_GeV;mb=m+card.delta_keV*1e-6;n=MN_GEV;rows=[];mu=(-.5,.5)
    for nucleon in ('proton','neutron'):
        matrix=lambda p:card.matrix(p,nucleon)
        for energy in kinetics:
            w=max(m,mb)+n+energy
            a,beta=project_scalar(matrix,m,mb,n,w,order=32)
            fine,_=project_scalar(matrix,m,mb,n,w,order=64)
            reverse,_=project_scalar(matrix,mb,m,n,w,order=64)
            size=max(np.max(abs(fine)),1e-30)
            integration=float(np.max(abs(fine-a))/size)
            herm=float(np.max(abs(reverse-fine.conj().transpose(0,2,1)))/size)
            errors=[]
            for z in (-.83,-.21,.37,.91):
                theta=np.arccos(z);got=np.zeros((2,2),complex)
                for a,J in enumerate(np.arange(.5,9.,1.)):
                    for f,mf in enumerate(mu):
                        for i,mi in enumerate(mu):got[f,i]+=16*np.pi/beta*(2*J+1)*fine[a,f,i]*wigner_half(J,mi,mf,theta)
                p=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=z)
                exact=scalar_helicity(matrix(p),theta)
                errors.append(float(np.linalg.norm(got-exact)/max(np.linalg.norm(exact),1e-30)))
            bound=float(max(np.linalg.svd(x,compute_uv=False)[0] for x in fine))
            if integration>2e-8 or herm>2e-8 or max(errors)>2e-7:raise ArithmeticError('Scalar partial-wave convergence/reverse/reconstruction failed')
            rows.append(dict(nucleon=nucleon,kinetic_GeV=energy,max_abs_eigenvalue=bound,
                quadrature_relative_error=integration,hermiticity_relative_error=herm,reconstruction_relative_error=max(errors)))
    return dict(points=rows,largest=max(r['max_abs_eigenvalue'] for r in rows),
        full_s_matrix_certificate=False,convention='S=1+2ia; sqrt(beta_in beta_out)/(32pi); J=1/2..17/2',
        scope='necessary finite-energy block bound; no omitted-channel/UV certificate')


def scalar_recoil_rate(card,energy,bank,return_audit=False):
    from .f_nuclear import SPINS, response_amplitudes, velocity_moment
    from .external_o1 import nuclei
    from .physics import KEV_GEV,C_CMS,DAY_SECONDS,GEV2_CM2,vmin,eta,helm_squared
    e=np.asarray(energy,float)
    if e.ndim!=1 or np.any(e<1) or np.any(e>700) or not np.isfinite(e).all():raise ValueError('No recoil extrapolation outside 1..700 keV')
    coefficients=compile_scalar(card);result=np.zeros(len(e));operators=set()
    for iso in nuclei('Xe'):
        A=iso['A'];ma=iso['nuclear_mass_GeV'];J=SPINS.get(A,0.);q=np.sqrt(2*ma*e*KEV_GEV);c=coefficients(-q*q)
        operators.update((np.where(np.any(c!=0,axis=(0,2)))[0]+1).tolist())
        W=bank.tables(A,e).copy() if A in SPINS else np.zeros((len(e),8,2,2))
        charge=np.array([A,108-A]);W[:,0]=(2*J+1)/(16*np.pi)*helm_squared(q,A)[:,None,None]*np.outer(charge,charge)
        # For c1,c7,c10 only, the published response contains no DM spin factor.
        # Tr_chi(I)/dim_chi=1 for both spin 0 and spin 1/2. No degeneracy multiplier.
        a0,a1=response_amplitudes(c,q,W,J);vm=vmin(e,card.mass_GeV,ma,card.delta_keV)
        result+=iso['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*ma/(2*np.pi)*(a0*eta(vm,card.halo)+a1*velocity_moment(vm,card.halo))
    if np.any(result<0) or not np.isfinite(result).all():raise ArithmeticError('Invalid scalar recoil spectrum')
    audit=dict(operators=sorted(operators),spin_DM=0,nuclear_bank_hash=bank.hash,version=VERSION,
        assumptions=['leading one-body O1/O7/O10 only','unchanged Helm M and odd-Xe spin responses','uncalibrated high-q nuclear uncertainty'])
    return (result,audit) if return_audit else result
