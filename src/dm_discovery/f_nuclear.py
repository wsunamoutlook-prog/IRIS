"""Declared Helm-density + external one-body spin/current research response.

Natural Xe includes every isotope. For J=0, Sigma/Delta/tilde-Phi responses are
selection-rule zeros; M uses Helm for ALL isotopes, preserving the recent LZ
baseline. Phi'' and its M interference are NOT supplied by this hybrid model:
O3/O12/O15 are rejected. High-q nuclear accuracy is not certified.
"""
from pathlib import Path
import hashlib,json,subprocess,shutil
import numpy as np
from .schemas import digest
from .external_o1 import nuclei
from .physics import MN_GEV, HBARC_GEV_FM, GEV2_CM2, KEV_GEV, C_CMS, C_KMS, DAY_SECONDS, eta, speed_pdf, vmin, helm_squared
from .f_matching import compile_nr

VERSION='f-natural-xe-helm-spin-1.1.0'
SUPPORTED=(1,4,5,6,7,8,9,10,11,13,14)
SPINS={129:.5,131:1.5}
DMS='data/nuclear_reference_20260914/original/dmscatter-d5c4046b4d4cd715af12f1251fac40b6e25b85d5'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):Path(p).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')

def velocity_moment(vminimum,halo,order=64):
    """Integral f_lab(v)/v*(v^2-vmin^2) dv, stable positive quadrature."""
    vm=np.atleast_1d(vminimum);vmax=(halo.vesc_kms+halo.vlab_kms)/C_KMS;join=(halo.vesc_kms-halo.vlab_kms)/C_KMS
    nodes,weights=np.polynomial.legendre.leggauss(order);result=np.zeros_like(vm)
    for lo0,hi0 in ((0.,join),(join,vmax)):
        lo=np.maximum(vm,lo0);hi=np.full_like(lo,hi0);valid=hi>lo
        v=(lo[valid,None]+hi[valid,None])/2+(hi[valid,None]-lo[valid,None])*nodes/2
        result[valid]+=np.sum(weights*speed_pdf(v,halo)/v*(v-vm[valid,None])*(v+vm[valid,None]),axis=1)*(hi[valid]-lo[valid])/2
    return result


def response_amplitudes(cpn,q,W,spin):
    """AFH Eq40 response contraction; W order M,Sigma'',Sigma',Phi'',PhiT,Delta,PhiM,DeltaSigma.

    Project q is delivered to target, opposite AFH q=pchi_out-pchi_in.
    Convert every odd-q NR coefficient before using the published responses.
    This sign matters for Delta-Sigma interference (e.g. AV/anapole).
    """
    c=cpn.copy()
    for op in (3,5,9,10,11,13,14):c[:,op-1]*=-1
    c=np.stack([c[:,:,0]+c[:,:,1],c[:,:,0]-c[:,:,1]],axis=-1)
    c={i+1:c[:,i] for i in range(15)};Q=q*q/MN_GEV**2
    # Complex transition coefficients require conjugation before taking the
    # real nuclear contraction. No absolute-value replacement of interference.
    outer=lambda a,b:(a[:,:,None]*b[:,None,:].conj()).real
    z=np.zeros((len(q),2,2));r0=np.zeros((len(q),8,2,2));r1=r0.copy()
    r0[:,0]=outer(c[1],c[1])+Q[:,None,None]/4*outer(c[11],c[11])
    longitudinal=c[4]+Q[:,None]*c[6]
    r0[:,1]=outer(longitudinal,longitudinal)/16+Q[:,None,None]/4*outer(c[10],c[10])
    r0[:,2]=(outer(c[4],c[4])+Q[:,None,None]*outer(c[9],c[9]))/16
    r0[:,4]=Q[:,None,None]**2/16*outer(c[13],c[13])
    r0[:,5]=Q[:,None,None]/4*(Q[:,None,None]*outer(c[5],c[5])+outer(c[8],c[8]))
    r0[:,7]=Q[:,None,None]/4*(outer(c[5],c[4])-outer(c[8],c[9]))
    r1[:,0]=(Q[:,None,None]*outer(c[5],c[5])+outer(c[8],c[8]))/4
    r1[:,1]=Q[:,None,None]/16*outer(c[13],c[13])
    r1[:,2]=outer(c[7],c[7])/8+Q[:,None,None]/32*outer(c[14],c[14])
    norm=4*np.pi/(2*spin+1)
    a0=norm*np.sum(r0*W,axis=(1,2,3));a1=norm*np.sum(r1*W,axis=(1,2,3))
    if np.any(a0<0) or np.any(a1<0) or not np.isfinite(a0+a1).all():raise ArithmeticError('Negative/nonfinite full nuclear response; no clipping/PSD projection')
    return a0,a1


class SpinBank:
    def __init__(self,path):
        path=Path(path);self.manifest=json.loads((path/'manifest.json').read_text());self.hash=digest(self.manifest)
        if self.manifest.get('status')!='passed' or not self.manifest.get('validation') or not all(x.get('passed') for x in self.manifest['validation']):
            raise ValueError('Nuclear bank has no successful independent interpolation checks')
        for name,h in self.manifest['output_hashes'].items():
            if sha(path/name)!=h:raise ValueError('Nuclear bank hash mismatch')
        with np.load(path/'spin.npz') as z:self.energy=z['energy'];self.W={A:z[str(A)] for A in SPINS}
    def tables(self,A,energy):
        e=np.asarray(energy)
        if e.min()<self.energy[0] or e.max()>self.energy[-1]:raise ValueError('No nuclear response extrapolation')
        if np.array_equal(e,self.energy):return self.W[A]
        cols=self.W[A].reshape(len(self.energy),-1)
        return np.array([np.interp(e,self.energy,c) for c in cols.T]).T.reshape(len(e),8,2,2)


def build_spin_bank(root,out):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=False)
    binary=root/'.runtime/dmscatter-reference17-20260914/bin/dmscatter';original=root/DMS
    energy=np.arange(1.,700.01,1.);checks=np.array([1.5,3.5,20.5,60.5,110.5,200.5,248.5,350.5,500.5,699.5])
    protocol=dict(interpolation='linear E; direct midpoint reference',relative_matrix_tolerance=.003,
        absolute_matrix_tolerance=2e-7,energies=energy.tolist(),checks=checks.tolist(),scope='nuclear model calculation, not experiment',
        M='Helm all natural Xe',missing_Phi_double_prime='O3/O12/O15 rejected',version=VERSION)
    write(out/'protocol.json',protocol);arrays={'energy':energy};ledger=[];diagnostics=[]
    for isotope in nuclei('Xe'):
        A=isotope['A']
        if A not in SPINS:continue
        all_e=np.r_[energy,checks];q=np.sqrt(2*isotope['nuclear_mass_GeV']*all_e*KEV_GEV)
        inputs=q*q/(2*A*.938272*KEV_GEV)
        run=out/str(A);run.mkdir();density=original/'targets/Xe'/f'xe{A}gcn.dres';shutil.copyfile(density,run/'target.dres')
        (run/'energies.dat').write_text(''.join(f'{e:.17e}\n' for e in inputs));text=f'ws\n54\n{A-54}\nrun\ntarget\nenergies.dat\n'
        b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        (run/'run.control').write_text(f'useenergyfile 1\nfemtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n')
        (run/'run.input').write_text(text)
        proc=subprocess.run([str(binary)],input=text,text=True,capture_output=True,cwd=run,timeout=300)
        (run/'stdout.txt').write_text(proc.stdout);(run/'stderr.txt').write_text(proc.stderr)
        if proc.returncode:raise ArithmeticError('Nuclear reference process failed')
        raw=np.loadtxt(run/'nucresponse_spectra.dat')[:,1:].reshape(len(all_e),8,2,2).transpose(0,1,3,2)
        # dmscatter order -> AFH response order. Its last cross response is
        # Sigma-Delta oriented; transpose to Delta-Sigma (see nucresponselib).
        W=raw[:,[0,5,4,1,2,3,6,7]].copy()
        W[:,7]=W[:,7].transpose(0,2,1)
        arrays[str(A)]=W[:len(energy)]
        approx=np.array([np.interp(checks,energy,c) for c in arrays[str(A)].reshape(len(energy),-1).T]).T.reshape(len(checks),8,2,2)
        for i,e in enumerate(checks):
            for response in (1,2,4,5,7):
                actual=W[len(energy)+i,response];err=np.max(abs(approx[i,response]-actual));scale=np.max(abs(actual))
                good=err<=protocol['absolute_matrix_tolerance']+protocol['relative_matrix_tolerance']*scale
                diagnostics.append(dict(A=A,E=float(e),response=response,error=float(err),scale=float(scale),passed=bool(good)))
        ledger.append(dict(A=A,binary_sha256=sha(binary),density_sha256=sha(density),output_sha256=sha(run/'nucresponse_spectra.dat')))
    np.savez_compressed(out/'spin.npz',**arrays)
    write(out/'manifest.json',dict(version=VERSION,ledger=ledger,validation=diagnostics,
        status='passed' if all(d['passed'] for d in diagnostics) else 'failed',output_hashes={'spin.npz':sha(out/'spin.npz')},
        nuclear_uncertainty_certified=False,precision_inference_eligible=False))
    if not all(d['passed'] for d in diagnostics):raise ArithmeticError('Nuclear interpolation validation failed')
    return SpinBank(out)


def recoil_rate(card,energy,bank,*,return_audit=False):
    e=np.asarray(energy,float)
    if e.ndim!=1 or not np.isfinite(e).all() or np.any(e<1) or np.any(e>700):raise ValueError('Declared response energy interval is 1..700 keV')
    from .f_loops import has_loop,tree_card
    from .fermion_space import FermionSpace,compile_space
    coefficients,reports=(compile_space(card) if isinstance(card,FermionSpace) else compile_nr(card));result=np.zeros(len(e));operators=set()
    tree_coefficients=compile_nr(tree_card(card))[0] if has_loop(card) else None
    max_rate_correction=0.
    for isotope in nuclei('Xe'):
        A= isotope['A'];ma=isotope['nuclear_mass_GeV'];J=SPINS.get(A,0.)
        q=np.sqrt(2*ma*e*KEV_GEV);c=coefficients(-q*q)
        active=set((np.where(np.any(c!=0,axis=(0,2)))[0]+1).tolist());operators.update(active)
        if not active<=set(SUPPORTED):
            from .response_capability import MissingNuclearResponse
            raise MissingNuclearResponse('Missing natural-Xe Phi-double-prime/current response for '+str(sorted(active-set(SUPPORTED))),
                operators=sorted(active-set(SUPPORTED)),backend='legacy_hybrid')
        W=bank.tables(A,e).copy() if A in SPINS else np.zeros((len(e),8,2,2))
        charge=np.array([A,2*54-A]);W[:,0]=(2*J+1)/(16*np.pi)*helm_squared(q,A)[:,None,None]*np.outer(charge,charge)
        a0,a1=response_amplitudes(c,q,W,J)
        if tree_coefficients is not None:
            ct=tree_coefficients(-q*q);cl=c-ct
            l0,l1=response_amplitudes(cl,q,W,J);t0,t1=response_amplitudes(ct,q,W,J)
            # Retain |M_tree|^2 + 2 Re M_tree M_loop*, not |M_loop|^2.
            a0-=l0;a1-=l1
            for full,tree in ((a0,t0),(a1,t1)):
                if np.any(full<0):raise NotImplementedError('Fixed-order loop rate becomes negative; perturbative/cancellation domain unresolved')
                positive=tree>0
                if np.any(positive):max_rate_correction=max(max_rate_correction,float(np.max(abs(full[positive]/tree[positive]-1))))
            if max_rate_correction>.3:raise NotImplementedError('Combined loop rate correction exceeds declared 30% domain; amplitude cancellations require higher orders')
        vm=vmin(e,card.mass_GeV,ma,card.delta_keV)
        halo=a0*eta(vm,card.halo)+a1*velocity_moment(vm,card.halo)
        result+=isotope['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*ma/(2*np.pi)*halo
    if np.any(result<0) or not np.isfinite(result).all():raise ArithmeticError('Invalid full spectrum')
    audit=dict(operators=sorted(operators),matching=reports,nuclear_bank_hash=bank.hash,version=VERSION,
        loop_rate_order='tree squared plus tree-loop interference; loop squared omitted' if tree_coefficients else 'tree squared',
        maximum_loop_rate_correction=max_rate_correction,
        assumptions=['Leading one-body NR amplitudes','Helm M for all isotopes','GCN odd-Xe spin/current densities',
                     'No calibrated high-q nuclear error','1..700 keV energy window; no claim outside it'])
    from .incoming_population import apply_population
    result=apply_population(card,result,audit)
    return (result,audit) if return_audit else result
