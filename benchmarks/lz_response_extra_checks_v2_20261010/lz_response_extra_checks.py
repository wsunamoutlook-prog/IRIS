"""Additional bounded integration diagnostics; does not fit observations."""
from pathlib import Path
import argparse,shutil
import numpy as np
from lz_2d_fixed_model import ROOT,write
from dm_discovery.lz_response_latent import LatentResponse
from dm_discovery.lz_2d_approx import X_EDGES,Y_EDGES
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(exist_ok=False,parents=True)
    write(out/'protocol.json',dict(nr_energies_keV=[1,5.4,14,50,150,248,269.9,300,350],
        nr_relative_integrated_L1_tolerance=.0002,er_energy_steps_keV=[1,.5,.25],
        er_relative_integrated_L1_tolerance=.002,analysis_type='numerical_integration_not_data_fit',
        ER_domain_keV=[50,110],ER_region='S1c 500--600; logS2c 3.85--4.15',
        inference_tier='approximate_recast',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT)))
    path=ROOT/'benchmarks/lz_latent_response_v1_20261010'
    r=LatentResponse(path,panel_width=.5);fine=LatentResponse(path,panel_width=.25)
    e=np.array([1,5.4,14,50,150,248,269.9,300,350]);a=r.kernel('NR',e,X_EDGES,Y_EDGES,order=24)
    b=fine.kernel('NR',e,X_EDGES,Y_EDGES,order=48)
    nr=abs(a-b).sum((1,2))/b.sum((1,2))
    er=LatentResponse(path);arrays=[]
    for step in [1,.5,.25]:
        e=np.arange(50.,110.+step/4,step);w=np.full(len(e),step,dtype=float);w[[0,-1]]*=.5
        arrays.append(np.einsum('e,eij->ij',w,er.kernel('ER',e,[500,525,550,575,600],np.linspace(3.85,4.15,13),order=24)))
    err=[float(abs(a-arrays[-1]).sum()/arrays[-1].sum()) for a in arrays[:-1]]
    write(out/'summary.json',dict(NR_whole_ROI_relative_L1=nr.tolist(),NR_passed=bool(nr.max()<.0002),
        ER_relative_L1_vs_quarter_keV=err,ER_passed=bool(max(err)<.002),
        inference_tier='approximate_recast',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        independent_quanta_calls=0,statistical_toys=0,experimental_validation=False))
    shutil.copy2(__file__,out/Path(__file__).name)
    print((out/'summary.json').read_text())

if __name__=='__main__':main()
