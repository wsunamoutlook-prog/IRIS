"""Audit equal leading-current priors for the enlarged Dirac/vector search."""
from pathlib import Path
import argparse
import numpy as np
from three_spin_followup_20261017 import FermionCoordinates,VectorCoordinates,ROOT
from dm_discovery.fermion_space import compile_space as fermion_compile
from dm_discovery.spin_one import compile_space_vector
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint

def main(out):
    out.mkdir(parents=True,exist_ok=False)
    q=np.array([.005,.05,.15,.3,.45]);rtol=1e-6;atol=1e-14
    write(out/'protocol.json',dict(source_hash=source_fingerprint(ROOT),runner_sha256=sha(Path(__file__)),
        relative_tolerance=rtol,absolute_tolerance=atol,q_GeV=q.tolist(),
        purpose='same leading NR coefficient priors, not same spin traces or relativistic amplitudes',
        inference_tier='synthetic_test',observations_used=False))
    rows=[]
    for branch in ('elastic','endothermic','exothermic'):
        f=FermionCoordinates(branch);v=VectorCoordinates(branch)
        for fi,vi,label in ((15,12,'AA vs JA'),(16,13,'AV vs JV')):
            xf=f.seed(fi);xv=v.seed(vi)
            values=[.4,-.3,-.7,.8]+([.2,.1,-.15,.6] if branch!='elastic' else [])
            xf[f.slices[fi]]=values;xv[v.slices[vi]]=values
            fc=f.make(xf);vc=v.make(xv);ff,_=fermion_compile(fc)
            a=ff(-q*q);b=compile_space_vector(vc)(-q*q)[:,3]
            err=float(np.max(abs(a-b)));scale=float(np.max(abs(b)))
            ok=err<=atol+rtol*scale
            rows.append(dict(branch=branch,pair=label,delta_keV=fc.delta_keV,max_absolute_error=err,
                relative_max_norm_error=err/scale,passed=bool(ok),
                fermion=fc.model_dump(mode='json'),vector=vc.model_dump(mode='json')))
            if not ok:
                write(out/'checks.json',rows)
                raise ArithmeticError('Counterpart coefficient priors disagree')
    write(out/'checks.json',rows)
    summary=dict(status='passed',source_hash=source_fingerprint(ROOT),cases=len(rows),
        max_relative_error=max(r['relative_max_norm_error'] for r in rows),
        inference_tier='synthetic_test',dataset_hash=None)
    write(out/'summary.json',summary);print(summary)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    main(p.parse_args().output)
