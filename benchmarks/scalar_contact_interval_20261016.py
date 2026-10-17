"""Interval bound on the two allowed D<=8 contact partial-wave matrices.

Certifies a retained tree-block norm criterion on a finite energy interval
when the conservative bound passes. No all-order or omitted-channel claim.
"""
import numpy as np
from mpmath import iv
from dm_discovery.physics import MN_GEV
from dm_discovery.scalar_space import LABELS
from scalar_contact_waves_20261016 import waves
iv.dps=40

def real(v):return iv.mpf(float(v))
def complex_value(a,b=0.):return iv.mpc(real(a),real(b))

def segment(card,coefficient,lo,hi):
    if card.exchanges or card.max_dimension>8:raise ValueError('Only local D<=8 contacts')
    m0=card.mass_GeV;mb0=m0+card.delta_keV*1e-6
    m,mb,n=real(m0),real(mb0),real(MN_GEV);ref=real(card.reference_GeV)
    w=real(max(m0,mb0))+n+iv.mpf([float(lo),float(hi)])
    def momentum(mm):return iv.sqrt((w-mm-n)*(w+mm+n)*(w-mm+n)*(w+mm-n))/(2*w)
    pi,po=momentum(m),momentum(mb);Ei,Eo=iv.sqrt(n*n+pi*pi),iv.sqrt(n*n+po*po);ai,ao=iv.sqrt(Ei+n),iv.sqrt(Eo+n)
    t0=2*n*n-2*Ei*Eo;t1=2*pi*po;z0=2*w*w+t0-m*m-mb*mb-2*n*n;d=m*m-mb*mb;ms=m+mb
    x0,x1,y0,y1=-t0/ref**2,-t1/ref**2,z0/ref**2,t1/ref**2
    beta=iv.sqrt((2*pi/w)*(2*po/w));C=real(coefficient);rows=[]
    for N in ('proton','neutron'):
        f0=[complex_value(0) for _ in range(4)];f1=[complex_value(0) for _ in range(4)]
        for term in card.terms:
            r=getattr(term,N).polynomial();im=getattr(term,N+'_imag').polynomial()
            poly={key:complex_value(r.get(key,0),im.get(key,0)) for key in set(r)|set(im)}
            if any(sum(key)>1 for key in poly):raise ValueError('Nonlinear canonical contact dressing')
            c0=poly.get((0,0),complex_value(0));cx=poly.get((1,0),complex_value(0));cy=poly.get((0,1),complex_value(0))
            if term.direction in LABELS[:4]:
                i=LABELS.index(term.direction);f0[i]+=C*(c0+cx*x0+cy*y0);f1[i]+=C*(cx*x1+cy*y1)
            elif term.direction=='DV':
                if any(key!=(0,0) for key in poly):raise ValueError('D>8 DV dressing')
                f0[1]+=C*c0*iv.j*2*n*d/(ms*ref**2);f0[3]+=C*c0*t0/ref**2;f1[3]+=C*c0*t1/ref**2
            elif term.direction=='DA':
                if any(key!=(0,0) for key in poly):raise ValueError('D>8 DA dressing')
                f0[0]+=C*c0*2*n*z0/(ms*ref**2);f1[0]+=C*c0*2*n*t1/(ms*ref**2)
                f0[2]+=C*c0*(t0-4*n*n)/ref**2;f1[2]+=C*c0*t1/ref**2
            else:raise ValueError('D>8 tensor block')
        sums=[real(0),real(0)]
        for ro in (1,-1):
            for ri in (1,-1):
                S=ao*ai-ro*ri*pi*po/(ao*ai)
                P=iv.j*(ri*pi*ao/ai-ro*po*ai/ao)
                V=2*w*(ao*ai+ro*ri*pi*po/(ao*ai))-2*n*S
                A=2*w*(ri*pi*ao/ai+ro*po*ai/ao)
                K=[ro*ri*ms*S,ro*ri*ms*P,ro*ri*V,ro*ri*A]
                P0=sum(f*K for f,K in zip(f0,K));P1=sum(f*K for f,K in zip(f1,K))
                a=(beta/(32*iv.pi)*(P0+ro*ri*P1/3),beta/(96*iv.pi)*P1)
                for j,z in enumerate(a):sums[j]+=abs(z)**2
        for j,total in enumerate(sums):
            upper=float(iv.sqrt(total).b)*(1+1e-8)
            rows.append(dict(nucleon=N,J=.5+j,upper=upper))
    return rows

def certificate(card,coefficient,levels=(64,256)):
    histories=[];final=[]
    for pieces in levels:
        edges=np.geomspace(.001,.1,pieces+1);rows=[]
        for a,b in zip(edges[:-1],edges[1:]):
            for row in segment(card,coefficient,a,b):rows.append(dict(energy_low=float(a),energy_high=float(b),**row))
        upper=max(r['upper'] for r in rows);histories.append(dict(pieces=pieces,upper=upper));final=rows
        if upper<=.5:break
    # Independent angular-quadrature checks live in scalar_contact_waves_v2;
    # here additionally check that midpoint spectral norms lie below intervals.
    c=card.model_copy(update={'coefficient_GeV_minus2':coefficient});checks=[]
    for i in np.linspace(0,len(edges)-2,9,dtype=int):
        energy=float(np.sqrt(edges[i]*edges[i+1]));r=final[4*i:4*i+4]
        for ni,N in enumerate(('proton','neutron')):
            aa=waves(c,energy,N)
            for j in range(2):
                actual=float(np.linalg.norm(aa[j],2));upper=r[2*ni+j]['upper'];assert actual<=upper
                checks.append(dict(energy=energy,nucleon=N,J=.5+j,actual=actual,interval_upper=upper))
    upper=max(r['upper'] for r in final)
    largest_checked=max(r['actual'] for r in checks)
    status=('sampled_tree_block_violation' if largest_checked>.5*(1+1e-8) else
            'retained_tree_block_interval_bound_passed' if upper<=.5 else 'inconclusive_interval_bound')
    return dict(status=status,largest_checked_midpoint=largest_checked,
        upper=upper,criterion=.5,energy_interval_GeV=[.001,.1],all_J=True,J_greater_than_three_halves_zero='D<=8 local angular identity',
        history=histories,segments=final,midpoint_checks=checks,arithmetic='mpmath interval40 digits; floats interpreted as exact input constants; 1e-8 final numerical padding',
        full_S_matrix_unitarity=False,UV_completion=False)
