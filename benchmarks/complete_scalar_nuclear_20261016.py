"""Independent spin-zero O1/O3/O7/O10 reference; no LZ fit."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import argparse
import numpy as np
from nuclear_density_reference import run_reference,ORIGINAL,BINARIES
from scalar_nuclear_feasibility_20261016 import reference_velocity_ratio
from dm_discovery.complete_nuclear import response,VERSION,SUPPORTED
from dm_discovery.f_nuclear import sha,write
from dm_discovery.physics import HBARC_GEV_FM
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]
SUPPORTED=(1,3,7,10)

def table(raw):
    w=raw[:,1:].reshape(len(raw),8,2,2).transpose(0,1,3,2)[:,[0,5,4,1,2,3,6,7]].copy()
    w[:,7]=w[:,7].transpose(0,2,1)
    return w

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--model',choices=['gcn','jj55'],default='gcn');p.add_argument('--corrected-reference',action='store_true');a=p.parse_args()
    if a.corrected_reference:BINARIES['export17']=ROOT/'.runtime/dmscatter-isospin-reference-20261016/bin/dmscatter'
    a.output.mkdir(parents=True,exist_ok=False);out=a.output
    energy=np.arange(1.,700.001,.25);checks=np.array([1.125,3.625,20.125,60.625,110.125,200.625,248.125,350.625,500.125,699.625])
    protocol=dict(relative_rate_ratio_tolerance=2e-4,absolute_ratio_tolerance=1e-14,interpolation_relative_tolerance=.003,
      interpolation_absolute_tolerance=2e-7,model=a.model,source_hash=source_fingerprint(ROOT),runner_sha256=sha(Path(__file__)),
      reference='dmscatter independent Fortran contraction/integration; same GCN/JJ55 density; matched reference lowered Maxwellian only for benchmark',
      corrected_reference=a.corrected_reference,correction='O8/O9 isospin orientation in Sigma-Delta response, AFH Eq50; original failing benchmark retained' if a.corrected_reference else None,
      full_search_halo_unchanged=True,complex_validation='real plus imaginary amplitudes independently through real reference; real nuclear quadratic form')
    write(out/'protocol.json',protocol);arrays={'energy':energy};ledger=[];validation=[];comparisons=[]
    cases={}
    for op in SUPPORTED:
        c=np.zeros((15,2));c[op-1]=[1,-.7];cases[f'O{op}']=c
    for sign in (-1,1):
        for ops in ((1,3),):
            c=np.zeros((15,2))
            for i,op in enumerate(ops):c[op-1]=np.array([.3+.2*i,-.7+.1*i])*(sign if i else 1)
            cases['_'.join(map(str,ops))+f'_{sign}']=c
    rng=np.random.default_rng(20261016)
    c=rng.normal(size=(15,2))+1j*rng.normal(size=(15,2));c[[i-1 for i in range(1,16) if i not in SUPPORTED]]=0;cases['complex_all']=c
    Es=np.array([10.,150.,246.,500.]);mass=1000.
    for A in (128,129,130,131,132,134,136):
        J={129:.5,131:1.5}.get(A,0.);b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        ctrl=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
        density=ORIGINAL/'targets/Xe'/f'xe{A}{a.model}.dres'
        # Target-specific conversion at production physical masses.
        from dm_discovery.external_o1 import nuclei
        n=next(i['nuclear_mass_GeV'] for i in nuclei('Xe') if i['A']==A)
        raw,meta=run_reference(out,f'{A}_bank','export17',density,'ws',54,A-54,np.r_[energy,checks]*n/(A*.938272),ctrl);ledger.append(meta);W=table(raw)
        arrays[str(A)]=W[:len(energy)]
        approx=np.array([np.interp(checks,energy,v) for v in arrays[str(A)].reshape(len(energy),-1).T]).T.reshape(len(checks),8,2,2)
        for i,e in enumerate(checks):
            for k in range(8):
                err=float(np.max(abs(approx[i,k]-W[len(energy)+i,k])));scale=float(np.max(abs(W[len(energy)+i,k])))
                validation.append(dict(A=A,E=e,response=k,error=err,scale=scale,passed=err<=2e-7+.003*scale))
        raw,meta=run_reference(out,f'{A}_W','export17',density,'ws',54,A-54,Es,ctrl);ledger.append(meta);W=table(raw)
        q=np.sqrt(2*A*.938272*Es*1e-6);mu=mass*A*.938272/(mass+A*.938272);moments=np.array([reference_velocity_ratio(x) for x in q/(2*mu)])
        base=np.zeros((len(Es),15,2));base[:,0]=1;a0,a1=response(base,q,W,J,dm_spin=0,nucleon_mass=.938272);baseours=a0+a1*moments
        refctrl=ctrl+'dmspin 0.0\nwimpmass 1000\nvearth 232\nmaxwellv0 220\nvescape 544\nquadrelerr 1e-8\n'
        ref,meta=run_reference(out,f'{A}_base','export17',density,'er',54,A-54,Es,refctrl+'coefnonrel 1 p 1\ncoefnonrel 1 n 1\n');ledger.append(meta);baseref=ref[:,1]
        for name,c in cases.items():
            a0,a1=response(np.broadcast_to(c,(len(Es),15,2)),q,W,J,dm_spin=0,nucleon_mass=.938272);ours=(a0+a1*moments)/baseours;refsum=np.zeros(len(Es))
            for label,part in (('real',c.real),('imag',c.imag)):
                if not np.any(part):continue
                commands=refctrl
                for op in SUPPORTED:
                    for i,N in enumerate(('p','n')):
                        v=part[op-1,i]*(-1 if op in (3,5,9,10,11,13,14) else 1)
                        if v:commands+=f'coefnonrel {op} {N} {v:.17e}\n'
                ref,meta=run_reference(out,f'{A}_{name}_{label}','export17',density,'er',54,A-54,Es,commands);ledger.append(meta);refsum+=ref[:,1]
            expected=refsum/baseref
            for i,e in enumerate(Es):
                diff=abs(ours[i]-expected[i]);scale=max(abs(ours[i]),abs(expected[i]));ok=diff<=1e-14+2e-4*scale
                comparisons.append(dict(A=A,case=name,energy_keV=e,actual_ratio=float(ours[i]),reference_ratio=float(expected[i]),absolute_error=float(diff),relative_error=float(diff/max(scale,1e-100)),passed=bool(ok)))
        print(A,'max ratio error',max(r['relative_error'] for r in comparisons if r['A']==A),flush=True)
    np.savez_compressed(out/'responses.npz',**arrays)
    passed=all(t['passed'] for t in validation+comparisons)
    write(out/'rate_comparisons.json',comparisons);write(out/'reference_calls.json',ledger)
    write(out/'manifest.json',dict(status='passed' if passed else 'failed',dm_spin=0,version=VERSION,evaluator_version=EVALUATOR_VERSION,
       source_hash=source_fingerprint(ROOT),inference_tier='synthetic_test',dataset_hash=None,nuclear_model=a.model,
       outputs={'responses.npz':sha(out/'responses.npz')},validation=validation,reference_comparisons=len(comparisons),
       max_relative_error=max(t['relative_error'] for t in comparisons),reference_calls=len(ledger),absent=[124,126],physical_error_certified=False))
    if not passed:raise SystemExit('Independent benchmark failed; preserved artifacts')
if __name__=='__main__':main()
