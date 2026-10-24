"""Independent Fortran O3/O12/O15 benchmark, with preserved pointwise evidence."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import argparse,json
from pathlib import Path
import numpy as np
from nuclear_density_reference import run_reference,ORIGINAL
from scalar_nuclear_feasibility_20261016 import reference_velocity_ratio
from complete_nuclear_20261016 import table
from dm_discovery.search_nuclear import Bank,BANK_PATH,isotope_response
from dm_discovery.irreducible_response import response,standard_coefficients
from dm_discovery.physics import HBARC_GEV_FM
from dm_discovery.external_o1 import nuclei
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

ROOT=Path(__file__).resolve().parents[1]
def save(p,d):p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);out=p.parse_args().output
    out.mkdir(parents=True,exist_ok=False)
    protocol=dict(reference='unmodified dmscatter reference17 independent Fortran response and lowered-Maxwellian rate; same GCN nuclear density',
        rate_relative_tolerance=2e-4,rate_absolute_tolerance=1e-14,
        matrix_relative_tolerance=.003,matrix_absolute_tolerance=2e-7,
        note='No modified O8/O9 reference needed: this benchmark only uses O1/3/11/12/15',
        evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        energy_keV=[10.125,150.125,248.125,500.125],inference_tier='synthetic_test',data_used=False)
    save(out/'protocol.json',protocol)
    bank=Bank(ROOT/BANK_PATH);E=np.array(protocol['energy_keV']);cases={}
    for op in (3,12,15):
        c=np.zeros((15,2),complex);c[op-1]=[1,-.7];cases['O'+str(op)]=c
    for sign in (-1,1):
        for ops in ((1,3),(11,12,15)):
            c=np.zeros((15,2),complex)
            for i,op in enumerate(ops):c[op-1]=np.array([.3+.2*i,-.7+.1*i])*(sign if i else 1)
            cases['_'.join(map(str,ops))+f'_{sign}']=c
    rng=np.random.default_rng(20261024);c=np.zeros((15,2),complex)
    for op in (1,3,11,12,15):c[op-1]=rng.normal(size=2)+1j*rng.normal(size=2)
    cases['complex_interference']=c
    comparisons=[];matrices=[];calls=[]
    for iso in nuclei('Xe'):
        A=iso['A']
        if A not in bank.W:continue
        J={129:.5,131:1.5}.get(A,0.);b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        ctrl=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
        density=ORIGINAL/'targets/Xe'/f'xe{A}gcn.dres'
        # Reference uses mA=A*.938272; convert its input energy to match our q.
        eref=E*iso['nuclear_mass_GeV']/(A*.938272)
        raw,meta=run_reference(out,f'{A}_W','export17',density,'ws',54,A-54,eref,ctrl);calls.append(meta);W=table(raw)
        approximate=bank.tables(A,E)
        for i,e in enumerate(E):
            for k in range(8):
                error=float(np.max(abs(approximate[i,k]-W[i,k])));scale=float(np.max(abs(W[i,k])))
                matrices.append(dict(A=A,energy_keV=e,response=k,absolute_error=error,scale=scale,passed=error<=2e-7+.003*scale))
        q=np.sqrt(2*iso['nuclear_mass_GeV']*E*1e-6);mu=1000*A*.938272/(1000+A*.938272)
        moment=np.array([reference_velocity_ratio(v) for v in q/(2*mu)])
        base=np.zeros((len(E),15,2));base[:,0]=1
        b0,b1=response(standard_coefficients(base),q,W,J,.5,nucleon_mass=.938272);baseours=b0+b1*moment
        refctrl=ctrl+'dmspin 0.5\nwimpmass 1000\nvearth 232\nmaxwellv0 220\nvescape 544\nquadrelerr 1e-8\n'
        raw,meta=run_reference(out,f'{A}_base','export17',density,'er',54,A-54,eref,refctrl+'coefnonrel 1 p 1\ncoefnonrel 1 n 1\n');calls.append(meta);baseref=raw[:,1]
        for label,c in cases.items():
            cc=np.broadcast_to(c,(len(E),15,2))
            a0,a1=response(standard_coefficients(cc),q,W,J,.5,nucleon_mass=.938272)
            ours=(a0+a1*moment)/baseours;refsum=np.zeros(len(E))
            for part,values in (('real',c.real),('imag',c.imag)):
                if not np.any(values):continue
                command=refctrl
                for op in (1,3,11,12,15):
                    for i,N in enumerate(('p','n')):
                        v=values[op-1,i]*(-1 if op in (3,11) else 1)
                        if v:command+=f'coefnonrel {op} {N} {v:.17e}\n'
                raw,meta=run_reference(out,f'{A}_{label}_{part}','export17',density,'er',54,A-54,eref,command);calls.append(meta);refsum+=raw[:,1]
            expected=refsum/baseref
            for i,e in enumerate(E):
                err=float(abs(ours[i]-expected[i]));scale=float(max(abs(ours[i]),abs(expected[i])))
                comparisons.append(dict(A=A,case=label,energy_keV=e,actual=float(ours[i]),reference=float(expected[i]),
                    absolute_error=err,relative_error=err/max(scale,1e-300),passed=err<=1e-14+2e-4*scale))
        print('isotope',A,'checked',flush=True)
    save(out/'rate_points.json',comparisons);save(out/'matrix_points.json',matrices);save(out/'reference_calls.json',calls)
    passed=all(x['passed'] for x in comparisons+matrices)
    summary=dict(protocol,status='passed' if passed else 'failed',rate_points=len(comparisons),matrix_points=len(matrices),
        maximum_rate_relative_error=max(x['relative_error'] for x in comparisons),nuclear_bank_hash=bank.hash,
        failed_rates=sum(not x['passed'] for x in comparisons),failed_matrices=sum(not x['passed'] for x in matrices),
        reference_calls=len(calls),missing_isotopes=[124,126],physical_nuclear_error_certified=False)
    save(out/'summary.json',summary);print(json.dumps(summary,indent=2))
    if not passed:raise SystemExit(1)

if __name__=='__main__':main()
