"""Shared one-body O1,O3..O15 response, with explicit isotope-domain gates.

AFH 1308.6288 Eq.40, project q into target, complex transition coefficients.
Not O2, arbitrary intrinsic-velocity currents, or a many-body accuracy claim.
The frozen hybrid backend is retained separately. All responses here come
from the same nuclear density, including M and interference responses.
"""
from pathlib import Path
import json
import numpy as np
from scipy.special import logsumexp
from .f_nuclear import sha, velocity_moment
from .external_o1 import nuclei
from .physics import MN_GEV, C_KMS, C_CMS, DAY_SECONDS, GEV2_CM2, KEV_GEV, eta, vmin
from .schemas import digest
from .spin_comparison import SharedForward, energy_knots
from .f_energy import aggregate
from .lz_ec_measured import LogTensor

VERSION = 'consistent-one-body-xe-1.0.0'
SPIN_RESPONSE_VERSION = 'standard-rank01-spin0-half-one-1.1.0'
SUPPORTED = (1,3,4,5,6,7,8,9,10,11,12,13,14,15)
SPINS = {129:.5,131:1.5}


def response(cpn, q, W, nuclear_spin, dm_spin=.5, nucleon_mass=MN_GEV):
    """Return coefficients of 1 and v_T_perp^2 in the spin-averaged square.

    W order: M,Sigma'',Sigma',Phi'',PhiT,Delta,M-Phi,Delta-Sigma.
    Re(z z*) is essential: complex relative phases are not squared separately.
    """
    c=np.asarray(cpn,complex).copy();q=np.asarray(q,float);W=np.asarray(W,float)
    if c.shape!=(len(q),15,2) or W.shape!=(len(q),8,2,2):raise ValueError('Response array shape mismatch')
    if dm_spin not in (0,.5,1) or np.any(c[:,1]) or not np.isfinite(c).all() or not np.isfinite(W).all():
        raise NotImplementedError('Only finite spin-0/half/one standard O1,O3..O15 coefficients; no arbitrary rank-two current')
    if dm_spin==0 and np.any(c[:,[i-1 for i in SUPPORTED if i not in (1,3,7,10)]]):
        raise ValueError('DM-spin operators are not scalar amplitudes')
    for op in (3,5,9,10,11,13,14):c[:,op-1]*=-1
    c=np.stack([c[:,:,0]+c[:,:,1],c[:,:,0]-c[:,:,1]],axis=-1)
    c={i+1:c[:,i] for i in range(15)};Q=(q/nucleon_mass)**2;Q=Q[:,None,None]
    o=lambda a,b:(a[:,:,None]*b[:,None,:].conj()).real
    j=dm_spin*(dm_spin+1)/3
    r0=np.zeros((len(q),8,2,2));r1=r0.copy()
    B=c[12]-Q[:,:,0]*c[15];L=c[4]+Q[:,:,0]*c[6]
    r0[:,0]=o(c[1],c[1])+j*Q*o(c[11],c[11])
    r1[:,0]=j*(Q*o(c[5],c[5])+o(c[8],c[8]))
    r0[:,1]=j/4*o(L,L)+Q/4*o(c[10],c[10])
    r1[:,1]=j/4*(o(c[12],c[12])+Q*o(c[13],c[13]))
    r0[:,2]=j/4*(o(c[4],c[4])+Q*o(c[9],c[9]))
    r1[:,2]=(Q*o(c[3],c[3])+o(c[7],c[7]))/8+j/8*(o(B,B)+Q*o(c[14],c[14]))
    r0[:,3]=Q*(Q/4*o(c[3],c[3])+j/4*o(B,B))
    r0[:,4]=Q*j/4*(o(c[12],c[12])+Q*o(c[13],c[13]))
    r0[:,5]=Q*j*(Q*o(c[5],c[5])+o(c[8],c[8]))
    r0[:,6]=Q*(o(c[1],c[3])+j*o(c[11],B))
    r0[:,7]=Q*j*(o(c[5],c[4])-o(c[8],c[9]))
    norm=4*np.pi/(2*nuclear_spin+1)
    a0=norm*np.sum(r0*W,axis=(1,2,3));a1=norm*np.sum(r1*W,axis=(1,2,3))
    if np.any(a0<0) or np.any(a1<0) or not np.isfinite(a0+a1).all():
        raise ArithmeticError('Negative/nonfinite complete response; no clipping or PSD repair')
    return a0,a1


class Bank:
    def __init__(self,path):
        self.path=Path(path);self.manifest=json.loads((self.path/'manifest.json').read_text())
        if self.manifest.get('version')!=VERSION or self.manifest['status']!='passed' or not self.manifest['validation'] or not all(x['passed'] for x in self.manifest['validation']):
            raise ValueError('All-current nuclear bank is not validated')
        for p,h in self.manifest['outputs'].items():
            if sha(self.path/p)!=h:raise ValueError('Nuclear input hash mismatch')
        self.hash=digest(self.manifest)
        with np.load(self.path/'responses.npz') as z:
            self.energy=z['energy'];self.W={int(k):z[k] for k in z.files if k!='energy'}
    def tables(self,A,e):
        if A not in self.W:raise NotImplementedError(f'Missing nuclear density for Xe{A}; not a zero response')
        e=np.asarray(e)
        if np.any(e<self.energy[0]) or np.any(e>self.energy[-1]):raise ValueError('No nuclear extrapolation')
        return np.array([np.interp(e,self.energy,v) for v in self.W[A].reshape(len(self.energy),-1).T]).T.reshape(len(e),8,2,2)


def isotope_domain(card,bank):
    v=(card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS
    gm=v*v/(np.sqrt(1-v*v)*(1+np.sqrt(1-v*v)));m=card.mass_GeV;rows=[]
    for iso in nuclei('Xe'):
        n=iso['nuclear_mass_GeV'];threshold=2*m*n*gm/(np.sqrt((m+n)**2+2*m*n*gm)+m+n)*1e6
        # Require closure for BOTH the exact and retained NR kinematics, so
        # a tiny threshold mismatch cannot hide an omitted isotope.
        nr=.5*m*n/(m+n)*v*v*1e6
        closed=card.delta_keV>max(threshold,nr)
        row=dict(A=iso['A'],available=iso['A'] in bank.W,closed=bool(closed),maximum_delta_exact_keV=float(threshold),maximum_delta_NR_keV=float(nr))
        rows.append(row)
    absent=[r['A'] for r in rows if not r['available'] and not r['closed']]
    if absent:raise NotImplementedError(f'Open Xe isotopes lack consistent densities: {absent}')
    return rows


def rate(card,energy,bank):
    from .scalar_space import ScalarSpace,compile_space
    from .f_matching import compile_nr
    from .fermion_space import FermionSpace,compile_space as compile_fermion
    scalar=isinstance(card,ScalarSpace);dmspin=0 if scalar else .5
    if card.exchanges:raise NotImplementedError('New all-current backend certified for contacts only; use prior pole/loop backend within its scope')
    states=isotope_domain(card,bank);coeff=compile_space(card) if scalar else (compile_fermion(card)[0] if isinstance(card,FermionSpace) else compile_nr(card)[0])
    e=np.asarray(energy,float)
    if e.ndim!=1 or not np.isfinite(e).all() or np.any(e<1) or np.any(e>700):raise ValueError('Recoil interval is 1..700 keV')
    result=np.zeros_like(e);operators=set()
    for iso,state in zip(nuclei('Xe'),states):
        if state['closed']:continue
        A=iso['A'];n=iso['nuclear_mass_GeV'];q=np.sqrt(2*n*e*KEV_GEV);c=coeff(-q*q)
        operators.update((np.where(np.any(c!=0,axis=(0,2)))[0]+1).tolist())
        a0,a1=response(c,q,bank.tables(A,e),SPINS.get(A,0),dmspin)
        vm=vmin(e,card.mass_GeV,n,card.delta_keV)
        result+=iso['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*n/(2*np.pi)*(a0*eta(vm,card.halo)+a1*velocity_moment(vm,card.halo))
    if np.any(result<0) or not np.isfinite(result).all():raise ArithmeticError('Invalid all-current recoil spectrum')
    audit=dict(version=VERSION,nuclear_bank_hash=bank.hash,nuclear_model=bank.manifest['nuclear_model'],operators=sorted(operators),isotopes=states,
        approximation='leading matched one-body NR amplitude squared; no systematic full D8 rate expansion',physical_nuclear_error_certified=False)
    from .incoming_population import apply_population
    return apply_population(card,result,audit),audit


class Forward(SharedForward):
    def __init__(self,root,bank):super().__init__(root);self.bank=Bank(bank)
    def __call__(self,card,*,direct=False):
        knots=np.unique(np.r_[energy_knots(card,self.grid),self.bank.energy]);lo,hi=knots[:-1],knots[1:];old=None;history=[]
        for order in (4,8,16):
            z,w=np.polynomial.legendre.leggauss(order);e=((hi+lo)[:,None]/2+(hi-lo)[:,None]/2*z).ravel();wt=((hi-lo)[:,None]/2*np.broadcast_to(w,(len(lo),order))).ravel()
            r,audit=rate(card,e,self.bank);weights=aggregate(self.grid,e,wt,r);norm=weights@self.acceptance
            if norm<=0:raise NotImplementedError('No accepted signal in declared isotope domain')
            err=None if old is None else float(abs(weights-old)@self.acceptance/norm);history.append(dict(order=order,relative_l1=err))
            if err is not None and err<1e-5:break
            old=weights
        else:raise ArithmeticError('All-current recoil integration unresolved')
        use=weights>0
        if direct:values=logsumexp(self.logs[:,use]+np.log(weights[use])[None,:,None,None],axis=1)
        else:
            sums=(weights@self.scaled).reshape(49,17,56)
            with np.errstate(divide='ignore'):values=np.log(sums)+self.offset
            for i in range(49):
                bad=(sums[i]<1e-250)|~np.isfinite(values[i])
                if bad.any():values[i][bad]=logsumexp(self.logs[i,use][:,bad]+np.log(weights[use])[:,None],axis=0)
        total=logsumexp(values,axis=(1,2));count=float(np.exp(total[24])*220*4710)
        if np.max(abs(np.exp(total-total[24])-1))>1e-10:raise ArithmeticError('Gain-dependent signal yield')
        audit.update(reference_selected_count=count,signal_kernel_hash=self.hash,quadrature=history)
        return LogTensor((values-total[:,None,None]).reshape(7,7,17,56),2),audit,weights
