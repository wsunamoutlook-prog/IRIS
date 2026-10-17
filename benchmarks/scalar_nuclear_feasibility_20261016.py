"""Independent O3 contraction and missing-isotope closure audit; no LZ fitting.

Uses a single GCN density model for M/Phi/interference. Does not replace the
production Helm bank or pretend that absent Xe124/126 densities exist.
"""
import os
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
import numpy as np
from scipy.integrate import quad
from nuclear_density_reference import run_reference,ORIGINAL
from dm_discovery.f_nuclear import velocity_moment,write,sha
from dm_discovery.physics import eta,HBARC_GEV_FM,C_KMS
from dm_discovery.schemas import Halo
from dm_discovery.external_o1 import nuclei
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]

def reference_velocity_ratio(vmin):
    """Independent integral of dmscatter's lowered Maxwellian, NOT project SHM.

    Its distributions.sshm subtracts exp(-vesc^2/v0^2) before truncation.
    Normalization cancels in I(v_perp^2)/I(1). Match its speed conversion too.
    """
    ve,v0,vesc=np.array([232.,220.,544.])*3.33564e-6
    def kernel(v):
        smooth=2*v if v<vesc-ve else (vesc**2-(v-ve)**2)/(2*ve)
        upper=v+ve if v<vesc-ve else vesc
        return np.pi*v0**2/ve*(np.exp(-((v-ve)/v0)**2)-np.exp(-(upper/v0)**2))-2*np.pi*np.exp(-(vesc/v0)**2)*smooth
    split=[x for x in (vesc-ve,) if vmin<x<vesc+ve]
    h0=quad(kernel,vmin,vesc+ve,points=split,epsabs=1e-28,epsrel=1e-10)[0]
    h1=quad(lambda v:kernel(v)*(v-vmin)*(v+vmin),vmin,vesc+ve,points=split,epsabs=1e-30,epsrel=1e-10)[0]
    return h1/h0

def scalar_response(c,q,W,J,mn=.938272):
    # Project q is opposite AFH. Convert O3 and O10, including their interference.
    c=c.copy();c[1]*=-1;c[3]*=-1
    c=np.stack([c[:,0]+c[:,1],c[:,0]-c[:,1]],axis=-1)
    out=lambda a,b:np.outer(c[a],c[b].conj()).real
    Q=q*q/mn**2
    a0=np.einsum('ij,eij->e',out(0,0),W[:,0])
    a0+=Q**2/4*np.einsum('ij,eij->e',out(1,1),W[:,3])
    a0+=Q*np.einsum('ij,eij->e',out(0,1),W[:,6])
    a0+=Q/4*np.einsum('ij,eij->e',out(3,3),W[:,1])
    a1=(Q*np.einsum('ij,eij->e',out(1,1),W[:,2])+np.einsum('ij,eij->e',out(2,2),W[:,2]))/8
    if np.any(a0<0) or np.any(a1<0):raise ArithmeticError('Negative response, no clipping')
    norm=4*np.pi/(2*J+1)
    return norm*a0,norm*a1

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    out=a.output;tol=2e-4
    write(out/'protocol.json',dict(relative_rate_ratio_tolerance=tol,energies_keV=[10,50,150,246,350,500],
         scope='independent dmscatter rate/contraction; shared GCN nuclear model, no experimental validation',
         reference_halo='native lowered Maxwellian in distributions.sshm; not the frozen production SHM',
         no_production_backend_change=True,source_hash=source_fingerprint(ROOT),runner_sha256=sha(Path(__file__))))
    energies=np.array([10.,50.,150.,246.,350.,500.]);mass=1000.;halo=Halo();ledger=[];rows=[];tables={}
    cases={
      'O1':np.array([[1.,1.],[0,0],[0,0],[0,0]]),
      'O3p':np.array([[0.,0.],[1,0],[0,0],[0,0]]),
      'O3n':np.array([[0.,0.],[0,1],[0,0],[0,0]]),
      'O3pn':np.array([[0.,0.],[1,-.7],[0,0],[0,0]]),
      'mixed_plus':np.array([[.01,-.004],[1.,-.7],[0,0],[0,0]]),
      'mixed_minus':np.array([[-.01,.004],[1.,-.7],[0,0],[0,0]]),
      'all_four':np.array([[.01,-.004],[1.,-.7],[10.,-7.],[.03,-.02]])}
    for A in (128,129,130,131,132,134,136):
        J={129:.5,131:1.5}.get(A,0.);b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        controls=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
        density=ORIGINAL/'targets/Xe'/f'xe{A}gcn.dres'
        raw,meta=run_reference(out,f'{A}_W','export17',density,'ws',54,A-54,energies,controls);ledger.append(meta)
        W=raw[:,1:].reshape(len(energies),8,2,2).transpose(0,1,3,2)[:,[0,5,4,1,2,3,6,7]];tables[str(A)]=W
        q=np.sqrt(2*A*.938272*energies*1e-6);mu=mass*A*.938272/(mass+A*.938272);v=q/(2*mu)
        moments=np.array([reference_velocity_ratio(x) for x in v]);refbase=base=None
        for name,c in cases.items():
            r0,r1=scalar_response(c,q,W,J);ours=r0+r1*moments
            ctrl=controls+'dmspin 0\nwimpmass 1000\nvearth 232\nmaxwellv0 220\nvescape 544\nquadrelerr 1e-8\n'
            for i,op in enumerate((1,3,7,10)):
                for j,N in enumerate(('p','n')):
                    value=c[i,j]*(-1 if op in (3,10) else 1)
                    if value:ctrl+=f'coefnonrel {op} {N} {value:.17e}\n'
            ref,meta=run_reference(out,f'{A}_{name}','export17',density,'er',54,A-54,energies,ctrl);ledger.append(meta)
            if name=='O1':base=ours;refbase=ref[:,1]
            for i,E in enumerate(energies):
                x=ours[i]/base[i];y=ref[i,1]/refbase[i];err=abs(x-y)/max(abs(x),abs(y),1e-100)
                rows.append(dict(A=A,case=name,energy_keV=E,actual_ratio=float(x),reference_ratio=float(y),relative_error=float(err),passed=bool(err<tol)))
        print(A,max(x['relative_error'] for x in rows if x['A']==A),flush=True)
    np.savez_compressed(out/'direct_tables.npz',energy=energies,**tables)
    closure=[];vmax=(halo.vesc_kms+halo.vlab_kms)/C_KMS;gminus=vmax**2/(np.sqrt(1-vmax**2)*(1+np.sqrt(1-vmax**2)))
    for m,delta in ((870.3121691748038,350.),(1129.6787365538034,357.087723724829),(1000.,200.)):
        for iso in nuclei('Xe'):
            n=iso['nuclear_mass_GeV'];s=(m+n)**2+2*m*n*gminus
            dmax=2*m*n*gminus/(np.sqrt(s)+m+n)*1e6
            closure.append(dict(mass_GeV=m,delta_keV=delta,A=iso['A'],maximum_delta_exact_keV=float(dmax),
                kinematically_closed=bool(delta>dmax),density_available=iso['A'] not in (124,126)))
    summary=dict(status='passed' if all(x['passed'] for x in rows) else 'failed',source_hash=source_fingerprint(ROOT),
        evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,
        max_relative_rate_ratio_error=max(x['relative_error'] for x in rows),reference_calls=len(ledger),comparisons=len(rows),
        LZ_fits=0,production_integrated=False,complete_natural_Xe=False,
        interpretation='Missing 124/126 can be rigorously inactive at some endothermic points; a consistent GCN production bank still needs interpolation/positivity validation and paired baseline checks. No omission for open isotopes.')
    write(out/'rate_ratios.json',rows);write(out/'closure.json',closure);write(out/'reference_calls.json',ledger);write(out/'summary.json',summary)
    print(json.dumps(summary,indent=2))
    if summary['status']!='passed':raise SystemExit(1)
if __name__=='__main__':main()
