"""Independent Weyl-basis Born reference; imports no dm_discovery physics.

Explicit Lorentz-index sums rather than the production einsum contraction.
Spin columns use the same rest-frame spin labels, in a different gamma basis.
This verifies point-particle amplitudes, not nuclear or detector physics.
"""
from itertools import product, permutations
from math import cosh,sinh
import numpy as np
from scipy.integrate import quad

I=np.eye(2); Z=np.zeros((2,2))
PAULI=(np.array([[0,1],[1,0]]),np.array([[0,-1j],[1j,0]]),np.diag([1,-1]))
G=np.array([np.block([[Z,I],[I,Z]])]+[np.block([[Z,p],[-p,Z]]) for p in PAULI])
G5=np.diag([-1,-1,1,1]); ETA=np.array([1.,-1.,-1.,-1.])


def spinor(p,m):
    upper=np.sqrt(p[0]+m)*I
    lower=sum(p[j+1]*PAULI[j] for j in range(3))/np.sqrt(p[0]+m)
    return np.vstack((upper-lower,upper+lower))/np.sqrt(2)


def gamma(name,indices=()):
    if name=='S':return np.eye(4)
    if name=='P':return 1j*G5
    if name=='V':return G[indices[0]]
    if name=='A':return G[indices[0]]@G5
    a,b=indices
    return .5j*(G[a]@G[b]-G[b]@G[a])


def contact(t,point,boost=0.):
    """Unnormalized contact tensor; optional transported-spin z boost."""
    p=np.array(point.vectors())
    masses=(point.m_chi,point.m_target,getattr(point,'m_chi_out',point.m_chi),point.m_target)
    u=[spinor(v,m) for v,m in zip(p,masses)]
    if boost:
        s=cosh(boost/2)*np.eye(4)+sinh(boost/2)*G[0]@G[3]
        u=[s@v for v in u]
        e=p[:,0].copy();z=p[:,3].copy()
        p[:,0]=cosh(boost)*e+sinh(boost)*z
        p[:,3]=sinh(boost)*e+cosh(boost)*z
    ranks={'S':0,'P':0,'V':1,'A':1,'T':2}
    a,b=ranks[t.left],ranks[t.right]
    momenta={'k':p[0]+p[2],'l':p[1]+p[3],'q':p[0]-p[2]}
    total=np.zeros((4,4),complex)
    epschoices=tuple(permutations(range(4))) if t.epsilon else ((),)
    lc={idx:u[2].conj().T@G[0]@gamma(t.left,idx)@u[0] for idx in product(range(4),repeat=a)}
    rc={idx:u[3].conj().T@G[0]@gamma(t.right,idx)@u[1] for idx in product(range(4),repeat=b)}
    for values in product(range(4),repeat=len(t.pairs)):
        for eps in epschoices:
            inds=[0]*(a+b+len(t.momenta));factor=1.
            for (i,j),v in zip(t.pairs,values):
                inds[i]=inds[j]=v;factor*=ETA[v]
            for slot,v in zip(t.epsilon,eps):inds[slot]=v
            if eps:factor*=(-1)**sum(eps[i]>eps[j] for i in range(4) for j in range(i+1,4))
            for k,name in enumerate(t.momenta):factor*=momenta[name][inds[a+b+k]]
            total+=factor*np.kron(lc[tuple(inds[:a])],rc[tuple(inds[a:a+b])])
    return (1j**t.momenta.count('q'))*total


def scalar_born(pole,point,nucleon,incoming,outgoing):
    p=point.vectors()
    u=[spinor(p[0],point.m_chi),spinor(p[1],point.m_target),
       spinor(p[2],getattr(point,'m_chi_out',point.m_chi)),spinor(p[3],point.m_target)]
    dark=gamma('S')*pole.dark_scalar.array()[outgoing,incoming]+gamma('P')*pole.dark_pseudo.array()[outgoing,incoming]
    nucleon_vertex=gamma('S')*getattr(pole,nucleon+'_scalar')+gamma('P')*getattr(pole,nucleon+'_pseudo')
    return np.kron(u[2].conj().T@G[0]@dark@u[0],u[3].conj().T@G[0]@nucleon_vertex@u[1])/(pole.mass_GeV**2-point.t)


def dispersion_self_energy(z,mx,my,kappa):
    """Twice-subtracted dispersion below/on threshold; independent of B0."""
    threshold=(mx+my)**2
    if z>threshold:raise ValueError('No principal-value reference above threshold')
    def integrand(r):
        if r==0:return 0.
        x=threshold/r
        beta=np.sqrt((1-threshold/x)*(1-(mx-my)**2/x))
        return beta*r/(threshold*(threshold-z*r))
    return kappa*kappa*z*z/(16*np.pi**2)*quad(integrand,0.,1.,epsabs=0,epsrel=2e-11)[0] if z else 0.
