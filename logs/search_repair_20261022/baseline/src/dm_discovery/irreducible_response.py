"""Five one-nucleon currents, spin ranks 0..2; arXiv:2008.05120 Eqs.48,102.

q is delivered to the target. This is a finite NR response layer, NOT a
relativistic-amplitude generator or arbitrary-velocity completeness claim.
Complex p/n coefficients are combined before spin/isospin contractions.
"""
import numpy as np
from .physics import MN_GEV
from .amplitude_space import SIGMA, EPSILON

VERSION = 'five-currents-rank012-1.0.0'


def labels(spin):
    if spin not in (0, .5, 1):
        raise ValueError('Only spin 0, half and one are certified')
    out=[('M',0,0),('S',0,1),('P',0,1),('O',0,0)]
    for s in range(1,int(2*spin)+1):
        out += [('M',s,s),('O',s,s)]
        out += [(x,s,l) for x in ('S','P') for l in (s-1,s,s+1)]
        out += [('D',s,l) for l in (s-1,s)]
    return tuple(out)


def standard_coefficients(c):
    """Project's O1,O3..O15 -> the q-into-target convention of Eq.48."""
    mapping={1:('M',0,0,1),3:('P',0,1,1),4:('S',1,0,1),
        5:('D',1,1,1),6:('S',1,2,-1),7:('O',0,0,1),
        8:('D',1,0,1),9:('S',1,1,-1),10:('S',0,1,1),
        11:('M',1,1,1),12:('P',1,0,-1),13:('P',1,1,1),
        14:('O',1,1,1),15:('P',1,2,-1)}
    if np.any(np.asarray(c)[:,1]):raise NotImplementedError('O2 requires extra intrinsic currents')
    return {(x,s,l):sign*np.asarray(c)[:,op-1] for op,(x,s,l,sign) in mapping.items()
            if np.any(np.asarray(c)[:,op-1])}


def response_tensors(cpn,q,spin,nucleon_mass=MN_GEV):
    """Eight W coefficients: M,Sigma'',Sigma',Phi'',PhiT,Delta,M-Phi,Delta-Sigma.

    Return velocity-independent and v_perp^2 tensors. The mixed M-Phi
    isospin indices are transposed relative to Eq.102, to match our W bank.
    """
    q=np.asarray(q,float)
    if q.ndim!=1 or np.any(q<=0) or not np.isfinite(q).all():raise ValueError('Finite positive momentum required')
    allowed=set(labels(spin));z=np.zeros((len(q),2),complex);c={}
    for key,value in cpn.items():
        a=np.asarray(value,complex)
        if a.shape!=z.shape or not np.isfinite(a).all():raise ValueError('Coefficient shape/finite check failed')
        if key not in allowed and np.any(a):raise NotImplementedError('Current exceeds declared spin/current scope')
        c[key]=np.stack((a[:,0]+a[:,1],a[:,0]-a[:,1]),axis=-1)
    get=lambda x,s,l:c.get((x,s,l),z)
    outer=lambda a,b:(a[:,:,None]*b[:,None,:].conj()).real
    if nucleon_mass<=0:raise ValueError('Positive nucleon mass required')
    Q=(q/nucleon_mass)**2;Q=Q[:,None,None]
    r0=np.zeros((len(q),8,2,2));r1=r0.copy()
    for s in range(int(2*spin)+1):
        B=(1.,spin*(spin+1)/3,4/45*spin*(spin+1)*(spin*(spin+1)-.75))[s]
        M,O=get('M',s,s),get('O',s,s)
        r0[:,0]+=B*Q**s*outer(M,M)
        r1[:,2]+=B*Q**s/8*outer(O,O)
        if s==0:
            S,P=get('S',0,1),get('P',0,1)
            r0[:,1]+=Q/4*outer(S,S)
            r0[:,3]+=Q/4*outer(P,P)
            r0[:,6]-=outer(M,P)
            continue
        S0,S1,S2=(get('S',s,l) for l in (s-1,s,s+1))
        P0,P1,P2=(get('P',s,l) for l in (s-1,s,s+1))
        D0,D1=(get('D',s,l) for l in (s-1,s))
        S=S0-Q[:,:,0]*S2;P=P0-Q[:,:,0]*P2
        w=B*Q**(s-1);h=(s+1)/(2*s)
        r0[:,1]+=w/4*outer(S,S)
        r0[:,2]+=w*h/4*(outer(S0,S0)+Q*outer(S1,S1))
        r0[:,3]+=w/4*outer(P,P)
        r0[:,4]+=w*h/4*(outer(P0,P0)+Q*outer(P1,P1))
        r0[:,5]+=w*h*(outer(D0,D0)+Q*outer(D1,D1))
        r0[:,6]+=w*outer(M,P)
        r0[:,7]-=w*h*(outer(D1,S0)+outer(D0,S1))
    r1[:,0]=r0[:,5]
    r1[:,1]=r0[:,4]
    r1[:,2]+=r0[:,3]/2
    r0[:,3:]*=Q[:,None]
    return r0,r1


def response(cpn,q,W,nuclear_spin,spin,nucleon_mass=MN_GEV):
    r0,r1=response_tensors(cpn,q,spin,nucleon_mass);W=np.asarray(W)
    if W.shape!=r0.shape or not np.isfinite(W).all():raise ValueError('Nuclear response shape/finite check failed')
    norm=4*np.pi/(2*nuclear_spin+1)
    a,b=(norm*np.sum(r*W,axis=(1,2,3)) for r in (r0,r1))
    if np.any(a<0) or np.any(b<0):raise ArithmeticError('Negative nuclear response; no clipping')
    return a,b


def matrices(q,v,spin):
    """Independent explicit spin matrices implementing Eq.48, not Eq.102."""
    q=np.asarray(q,float)/MN_GEV;v=np.asarray(v,float)
    if abs(q@v)>1e-12*max(np.linalg.norm(q)*np.linalg.norm(v),1e-30):raise ValueError('Use inelastic transverse velocity; absorb longitudinal shifts into coefficients')
    d=int(2*spin+1);I=np.eye(d);N=SIGMA/2;k=np.kron
    if spin==0:S=np.zeros((3,1,1),complex)
    elif spin==.5:S=SIGMA/2
    elif spin==1:S=-1j*EPSILON[0,1:,1:,1:]
    else:raise ValueError('Unsupported spin')
    T=np.array([[(S[i]@S[j]+S[j]@S[i])/2-(spin*(spin+1)/3*I if i==j else 0)
                 for j in range(3)] for i in range(3)])
    nq=np.einsum('i,ijk->jk',q,N);nv=np.einsum('i,ijk->jk',v,N)
    nx=np.einsum('i,ijk->jk',np.cross(q,v),N)
    out={('M',0,0):k(I,np.eye(2)),('S',0,1):k(I,1j*nq),
         ('P',0,1):k(I,1j*nx),('O',0,0):k(I,nv)}
    for s in range(1,int(2*spin)+1):
        U=S if s==1 else 1j*np.einsum('i,ijab->jab',q,T)
        H=1j*np.einsum('i,iab->ab',q,U)
        uv=np.einsum('i,iab->ab',v,U)
        out['M',s,s]=k(H,np.eye(2));out['O',s,s]=k(H,nv)
        out['S',s,s-1]=sum(k(U[i],N[i]) for i in range(3))
        out['S',s,s]=sum(1j*EPSILON[0,i+1,j+1,l+1]*q[j]*k(U[i],N[l]) for i in range(3) for j in range(3) for l in range(3))
        out['S',s,s+1]=k(H,1j*nq)
        out['D',s,s-1]=k(uv,np.eye(2))
        out['D',s,s]=k(1j*np.einsum('i,iab->ab',np.cross(q,v),U),np.eye(2))
        out['P',s,s-1]=sum(EPSILON[0,i+1,j+1,l+1]*v[j]*k(U[i],N[l]) for i in range(3) for j in range(3) for l in range(3))
        out['P',s,s]=k(uv,1j*nq);out['P',s,s+1]=k(H,1j*nx)
    return out
