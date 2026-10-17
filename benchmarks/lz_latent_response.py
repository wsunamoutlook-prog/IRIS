"""Build a pinned NEST latent-parameter export and an independent MC check."""
from pathlib import Path
import argparse
import csv
import json
import subprocess
import numpy as np
from lz_nest_response import NEST,GCEM,BUILD,parameters,verify_original
from nuclear_density_reference import sha
from dm_discovery.lz_2d_approx import MomentResponse

ROOT=Path(__file__).resolve().parents[1]
POINTS=[('ER',10.),('ER',30.),('ER',70.),('ER',100.),('NR',50.),('NR',150.),('NR',248.),('NR',269.9)]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--draws',type=int,default=300000);a=p.parse_args()
    if not 10000<=a.draws<=1000000:raise ValueError('Bounded MC only')
    out=ROOT/a.output;out.mkdir(exist_ok=False,parents=True)
    verify_original(ROOT/'data/lz_round9_nest_20260914/nest_source.zip',NEST.parent)
    verify_original(ROOT/'data/lz_round9_gcem_20260914/gcem.zip',GCEM.parent)
    driver=ROOT/'benchmarks/nest_lz_latents.cpp';binary=out/'nest_lz_latents'
    command=['/usr/bin/clang++','-std=c++17','-O2','-fno-fast-math','-I'+str(NEST/'include/NEST'),
        '-I'+str(NEST/'include/Detectors'),'-I'+str(GCEM/'include'),str(driver),str(BUILD/'libNESTCore.a'),'-o',str(binary)]
    r=subprocess.run(command,capture_output=True,text=True,timeout=60)
    (out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    er,w,nr=parameters();prefix=' '.join(map(str,er+w+nr))+'\n'
    protocol=dict(kind='independent_GetQuanta_and_binomial_detector_check_not_experimental_validation',
        draws_per_point=a.draws,points=POINTS,seed=10102026,
        tolerances={'histogram_L1':.05,'probability_sum':1e-8},
        approximation='Mean Ni and recombination variance; Gaussian residual partition/detector fluctuations.',
        missing='2026 NR fluctuation calibration, detector maps/cuts, EC-specific spectra/response',
        skew_source='Pinned NEST.cpp GetQuanta, including Nq>10000 switch',
        quanta_calls=len(POINTS)*a.draws,calibration_toys=0,llm_calls=0)
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2))
    requests=[(k,e) for k,es in [('ER',np.arange(1.,200.01,.5)),('NR',np.r_[np.arange(1.,330.01,.5),np.arange(332.,700.01,2.),269.9])]
              for e in sorted(set(es))]
    inp=prefix+''.join(f'{k} {e}\n' for k,e in requests)
    (out/'parameters.input').write_text(inp)
    with (out/'latents.csv').open('x') as stdout,(out/'parameters.stderr').open('x') as stderr:
        subprocess.run([str(binary),'parameters'],input=inp,text=True,stdout=stdout,stderr=stderr,timeout=60).check_returncode()
    legacy=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    mc=prefix;bins=[]
    for kind,e in POINTS:
        m,c=legacy.distribution(kind,np.array([e]));sd=np.sqrt(np.diag(c[0]))
        x=m[0,0]+sd[0]*np.linspace(-4,4,17)
        y=10**(m[0,1]+sd[1]*np.linspace(-4,4,17))
        bins.append(dict(kind=kind,energy_keV=e,x_edges=x.tolist(),linear_s2_edges=y.tolist()))
        mc+=f'{kind} {e} {len(x)} {len(y)} '+' '.join(map(str,np.r_[x,y]))+'\n'
    (out/'mc.input').write_text(mc);(out/'mc_bins.json').write_text(json.dumps(bins,indent=2))
    with (out/'mc_histograms.csv').open('x') as stdout,(out/'mc.stderr').open('x') as stderr:
        subprocess.run([str(binary),'mc','10102026',str(a.draws)],input=mc,text=True,stdout=stdout,stderr=stderr,timeout=180).check_returncode()
    manifest=protocol|dict(command=command,driver_sha256=sha(driver),included_driver_sha256=sha(ROOT/'benchmarks/nest_lz_means.cpp'),
        library_sha256=sha(BUILD/'libNESTCore.a'),binary_sha256=sha(binary),latents_sha256=sha(out/'latents.csv'),
        mc_sha256=sha(out/'mc_histograms.csv'),nest_commit=NEST.name,
        status='generated_not_experimentally_validated')
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(dict(status=manifest['status'],latents_sha256=manifest['latents_sha256'],quanta_calls=manifest['quanta_calls'])))

if __name__=='__main__':main()
