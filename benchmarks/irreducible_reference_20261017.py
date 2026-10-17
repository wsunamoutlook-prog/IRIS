"""Independent archived WimPyDD 1.6.2 all-spin reference, unmodified vendor."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MPLCONFIGDIR']='/tmp/dm-mpl-extension'
from pathlib import Path
import argparse,json,sys,subprocess
import numpy as np
ROOT=Path(__file__).resolve().parents[1]

def worker(output):
    sys.path.insert(0,str(ROOT/'vendor/wimpydd-1.6.2'))
    import WimPyDD as WD
    rng=np.random.default_rng(571017);rows=[]
    base=[('M',0,0),('Sigma',0,1),('Phi',0,1),('Omega',0,0)]
    for spin in (0,.5,1):
        keys=base+[(x,s,l) for s in range(1,int(2*spin)+1) for x,ls in [('M',(s,)),('Omega',(s,)),('Sigma',(s-1,s,s+1)),('Phi',(s-1,s,s+1)),('Delta',(s-1,s))] for l in ls]
        cases=[]
        for key in keys:cases.append({key:np.array([1.,-.7])})
        for _ in range(6):cases.append({key:rng.normal(size=2)+1j*rng.normal(size=2) for key in keys})
        for A in (129,131):
            idx=list(WD.Xe.a).index(A)
            for q in (.03,.11,.3,.45):
                W=np.asarray(WD.Xe.func_w[idx](q),float)
                for no,c in enumerate(cases):
                    values=[]
                    for fn in (WD.eft_amplitude_squared,WD.eft_amplitude_squared1):
                        total=0.
                        for part in (np.real,np.imag):
                            d={k:part(v).tolist() for k,v in c.items()}
                            total+=float(fn(d,q,WD.Xe,idx,j_chi=spin))
                        values.append(total)
                    # Reference coefficients are already isoscalar/isovector.
                    rows.append(dict(spin=spin,A=A,J=float(WD.Xe.spin[idx]),q=q,case=no,
                        coefficients=[dict(key=k,re=v.real.tolist(),im=v.imag.tolist()) for k,v in c.items()],W=W.tolist(),reference=values))
    output.write_text(json.dumps(rows,allow_nan=False))

def run(out):
    from dm_discovery.f_nuclear import write,sha
    from dm_discovery.search import source_fingerprint
    from dm_discovery.irreducible_response import response
    from dm_discovery import EVALUATOR_VERSION
    out.mkdir(parents=True,exist_ok=False)
    write(out/'protocol.json',dict(relative_tolerance=2e-10,absolute_tolerance=1e-18,scope='independent published implementation and same archived nuclear matrices; no nuclear uncertainty or experiment calibration',reference='unmodified WimPyDD 1.6.2 all-spin API',vendor_sha256=sha(ROOT/'vendor/wimpydd-1.6.2/WimPyDD/package.py'),nucleon_mass_reference_GeV=.931,runner_sha256=sha(Path(__file__))))
    with (out/'worker.log').open('w') as f:
        subprocess.run([str(ROOT/'.venv-wimpydd/bin/python'),str(Path(__file__).resolve()),'--worker',str((out/'raw.json').resolve())],cwd=ROOT/'vendor/wimpydd-1.6.2',stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
    rows=json.loads((out/'raw.json').read_text());checks=[];names={'M':'M','Sigma':'S','Phi':'P','Omega':'O','Delta':'D'}
    for row in rows:
        c={}
        for r in row['coefficients']:
            iso=np.array(r['re'])+1j*np.array(r['im']);key=r['key'];c[names[key[0]],key[1],key[2]]=np.array([[(iso[0]+iso[1])/2,(iso[0]-iso[1])/2]])
        W=np.array(row['W']);W[6]=W[6].T
        ours=np.array(response(c,np.array([row['q']]),W[None],row['J'],row['spin'],nucleon_mass=.931))[:,0]
        ref=np.array(row['reference']);err=np.abs(ours-ref);scale=np.maximum(abs(ref),1e-25)
        checks.append(dict(spin=row['spin'],A=row['A'],q=row['q'],case=row['case'],ours=ours.tolist(),reference=ref.tolist(),relative_error=(err/scale).tolist(),passed=bool(np.all(err<=1e-18+2e-10*abs(ref)))))
    write(out/'comparisons.json',checks)
    result=dict(status='passed' if all(r['passed'] for r in checks) else 'failed',source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,comparisons=len(checks)*2,max_relative_error=max(max(r['relative_error']) for r in checks),failed=sum(not r['passed'] for r in checks))
    write(out/'summary.json',result);print(result,flush=True)
    if result['status']!='passed':raise SystemExit(1)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path);p.add_argument('--worker',type=Path);a=p.parse_args()
    worker(a.worker) if a.worker else run(a.output)
