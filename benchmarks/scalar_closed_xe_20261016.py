"""Research-only consistent GCN scalar response for kinematically closed Xe124/126.

Not a replacement production backend. Missing open isotopes always stop a run.
Uses the independently checked O1/O3/O7/O10 contraction, never Helm/Phi mixing.
"""
import os
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
import numpy as np
from scipy.special import logsumexp
from nuclear_density_reference import run_reference,ORIGINAL
from scalar_nuclear_feasibility_20261016 import scalar_response
from dm_discovery.scalar_space import compile_space
from dm_discovery.spin_comparison import SharedForward,energy_knots
from dm_discovery.f_energy import aggregate
from dm_discovery.lz_ec_measured import LogTensor
from dm_discovery.f_nuclear import write,sha,velocity_moment
from dm_discovery.physics import MN_GEV,HBARC_GEV_FM,C_KMS,C_CMS,DAY_SECONDS,GEV2_CM2,KEV_GEV,eta,vmin
from dm_discovery.external_o1 import nuclei
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]
AVAILABLE=(128,129,130,131,132,134,136)

def closure(card):
    v=(card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS
    gm=v*v/(np.sqrt(1-v*v)*(1+np.sqrt(1-v*v)));rows=[]
    for iso in nuclei('Xe'):
        ma=card.mass_GeV;n=iso['nuclear_mass_GeV'];ss=(ma+n)**2+2*ma*n*gm
        dmax=2*ma*n*gm/(np.sqrt(ss)+ma+n)*1e6
        rows.append(dict(A=iso['A'],maximum_delta_keV=float(dmax),closed=bool(card.delta_keV>dmax),available=iso['A'] in AVAILABLE))
    if any(not r['closed'] and not r['available'] for r in rows):raise NotImplementedError('An open isotope lacks its density: no natural-Xe prediction')
    return rows

def build(out,model='gcn'):
    if model not in ('gcn','jj55'):raise ValueError('Undeclared density model')
    out=Path(out);out.mkdir(parents=True,exist_ok=False);energy=np.arange(1.,700.001,.25)
    checks=np.array([1.125,3.625,20.125,60.625,110.125,200.625,248.125,350.625,500.125,699.625])
    write(out/'protocol.json',dict(relative_matrix_tolerance=.003,absolute_matrix_tolerance=2e-7,energy_step=.25,
          source_hash=source_fingerprint(ROOT),runner_sha256=sha(Path(__file__)),physical_nuclear_uncertainty=False,nuclear_model=model))
    arrays={'energy':energy};ledger=[];tests=[]
    for iso in nuclei('Xe'):
        A=iso['A']
        if A not in AVAILABLE:continue
        b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)));ee=np.r_[energy,checks]
        inputs=ee*iso['nuclear_mass_GeV']/(A*.938272)
        ctrl=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
        raw,meta=run_reference(out,str(A),'export17',ORIGINAL/'targets/Xe'/f'xe{A}{model}.dres','ws',54,A-54,inputs,ctrl);ledger.append(meta)
        W=raw[:,1:].reshape(len(ee),8,2,2).transpose(0,1,3,2)[:,[0,5,4,1,2,3,6,7]]
        arrays[str(A)]=W[:len(energy)]
        interp=np.array([np.interp(checks,energy,v) for v in arrays[str(A)].reshape(len(energy),-1).T]).T.reshape(len(checks),8,2,2)
        for i,e in enumerate(checks):
            for r in (0,1,2,3,6):
                err=float(np.max(abs(interp[i,r]-W[len(energy)+i,r])));scale=float(np.max(abs(W[len(energy)+i,r])))
                tests.append(dict(A=A,energy=e,response=r,error=err,scale=scale,passed=err<=2e-7+.003*scale))
        print(A,flush=True)
    np.savez_compressed(out/'responses.npz',**arrays)
    manifest=dict(status='passed' if all(t['passed'] for t in tests) else 'failed',source_hash=source_fingerprint(ROOT),
      evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,
      outputs={'responses.npz':sha(out/'responses.npz')},reference_calls=ledger,validation=tests,
      absent=[124,126],physical_error_certified=False,production_integrated=False,nuclear_model=model)
    write(out/'manifest.json',manifest)
    if manifest['status']!='passed':raise ArithmeticError('New GCN interpolation check failed')

class Bank:
    def __init__(self,path):
        path=Path(path);self.manifest=json.loads((path/'manifest.json').read_text());self.hash=digest(self.manifest)
        if self.manifest['status']!='passed' or not all(x['passed'] for x in self.manifest['validation']):raise ValueError('Unvalidated GCN bank')
        for p,h in self.manifest['outputs'].items():
            if sha(path/p)!=h:raise ValueError('Changed GCN bank')
        with np.load(path/'responses.npz') as z:self.energy=z['energy'];self.W={A:z[str(A)] for A in AVAILABLE}
    def tables(self,A,e):
        if A not in AVAILABLE:raise NotImplementedError('Missing isotope, never zero-filled')
        if min(e)<self.energy[0] or max(e)>self.energy[-1]:raise ValueError('No nuclear extrapolation')
        return np.array([np.interp(e,self.energy,v) for v in self.W[A].reshape(len(self.energy),-1).T]).T.reshape(len(e),8,2,2)

def rate(card,energy,bank):
    states=closure(card);cc=compile_space(card)
    if card.exchanges:raise NotImplementedError('This restricted nuclear pilot only accepts contacts')
    e=np.asarray(energy);result=np.zeros_like(e)
    if e.min()<1 or e.max()>700:raise ValueError('No recoil extrapolation')
    for iso,closed in zip(nuclei('Xe'),states):
        if closed['closed']:continue
        A=iso['A'];n=iso['nuclear_mass_GeV'];q=np.sqrt(2*n*e*KEV_GEV);c=cc(-q*q)
        if np.any(c[:,[i for i in range(15) if i not in (0,2,6,9)]]):raise NotImplementedError('Unsupported NR coefficient')
        W=bank.tables(A,e);J={129:.5,131:1.5}.get(A,0.)
        # Same contraction as the independent reference check, vectorized over
        # energy-dependent coefficients. Keep all M/Phi interference signs.
        c=c[:,[0,2,6,9]].copy();c[:,1]*=-1;c[:,3]*=-1
        c=np.stack([c[:,:,0]+c[:,:,1],c[:,:,0]-c[:,:,1]],axis=-1)
        outer=lambda a,b:(c[:,a,:,None]*c[:,b,None,:].conj()).real
        Q=q*q/MN_GEV**2
        r0=outer(0,0)*W[:,0]+Q[:,None,None]**2/4*outer(1,1)*W[:,3]+Q[:,None,None]*outer(0,1)*W[:,6]+Q[:,None,None]/4*outer(3,3)*W[:,1]
        r1=(Q[:,None,None]*outer(1,1)+outer(2,2))*W[:,2]/8
        a0=r0.sum(axis=(1,2))*4*np.pi/(2*J+1);a1=r1.sum(axis=(1,2))*4*np.pi/(2*J+1)
        if np.any(a0<0) or np.any(a1<0):raise ArithmeticError('Negative contraction; no clipping or PSD repair')
        vm=vmin(e,card.mass_GeV,n,card.delta_keV)
        result+=iso['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*n/(2*np.pi)*(a0*eta(vm,card.halo)+a1*velocity_moment(vm,card.halo))
    return result,states

class Forward(SharedForward):
    def __init__(self,root,bank):super().__init__(root);self.bank=Bank(bank)
    def __call__(self,card,*,direct=False):
        knots=np.unique(np.r_[energy_knots(card,self.grid),self.bank.energy]);lo,hi=knots[:-1],knots[1:];old=None;hist=[]
        for order in (4,8,16):
            z,w=np.polynomial.legendre.leggauss(order);e=((hi+lo)[:,None]/2+(hi-lo)[:,None]/2*z).ravel();wt=((hi-lo)[:,None]/2*np.broadcast_to(w,(len(lo),order))).ravel()
            r,closed=rate(card,e,self.bank);weights=aggregate(self.grid,e,wt,r);norm=weights@self.acceptance
            if norm<=0:raise NotImplementedError('No accepted scalar signal in restricted GCN pilot')
            err=None if old is None else float(abs(weights-old)@self.acceptance/norm);hist.append(dict(order=order,relative_l1=err))
            if err is not None and err<1e-5:break
            old=weights
        else:raise ArithmeticError('Restricted GCN recoil integration unresolved')
        use=weights>0;values=logsumexp(self.logs[:,use]+np.log(weights[use])[None,:,None,None],axis=1)
        total=logsumexp(values,axis=(1,2));count=float(np.exp(total[24])*220*4710)
        if np.max(abs(np.exp(total-total[24])-1))>1e-10:raise ArithmeticError('Gain-dependent signal yield')
        audit=dict(reference_selected_count=count,signal_kernel_hash=self.hash,nuclear_bank_hash=self.bank.hash,
            closure=closed,quadrature=hist,nuclear_model='consistent '+self.bank.manifest.get('nuclear_model','gcn')+' all open isotopes; closed 124/126 proven',
            official_response=False,physical_nuclear_error_certified=False,production_integrated=False)
        return LogTensor((values-total[:,None,None]).reshape(7,7,17,56),2),audit,weights

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--model',choices=['gcn','jj55'],default='gcn');a=p.parse_args();build(a.output,a.model)
