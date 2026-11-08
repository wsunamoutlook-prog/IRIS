"""Bounded independent upstream parameter/MC export; no fitted physics data."""
from pathlib import Path
import argparse,json,subprocess,hashlib
import numpy as np
from dm_discovery.lz_2d_approx import MomentResponse
ROOT=Path(__file__).resolve().parents[1]
NEST=ROOT/'data/lz_eft2024_public_20261025/original/nest-541b6430dae6ea289cf110c99f174a9187f7fdee'
GCEM=ROOT/'data/lz_round9_gcem_20260914/original/gcem-a20b0fc0206ff7d99a96fe4afdfe8205b01c8220/include'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--draws',type=int,default=300000);a=p.parse_args()
 if not 10000<=a.draws<=1000000:raise ValueError('Bounded reference draws')
 a.output.mkdir(parents=True,exist_ok=False);driver=ROOT/'benchmarks/nest_eft2024_latents.cpp';binary=a.output/'nest_latents'
 lib=ROOT/'.runtime/nest-eft2024-20261025/build/libNESTCore.a'
 cmd=['/usr/bin/clang++','-std=c++17','-O2','-fno-fast-math','-I'+str(NEST/'include/NEST'),'-I'+str(NEST/'include/Detectors'),'-I'+str(GCEM),str(driver),str(lib),'-o',str(binary)]
 r=subprocess.run(cmd,capture_output=True,text=True,timeout=90);(a.output/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 req=[(k,e) for k,es in [('ER',np.arange(1.,200.01,.5)),('NR',np.r_[np.arange(1.,330.01,.5),np.arange(332.,700.01,2.),269.9])] for e in sorted(set(es))]
 inp=''.join(f'{k} {e}\n' for k,e in req)
 with (a.output/'latents.csv').open('x') as h,(a.output/'parameters.stderr').open('x') as err:
  subprocess.run([str(binary),'parameters','25102501','0'],input=inp,text=True,stdout=h,stderr=err,timeout=60).check_returncode()
 points=[('ER',10.),('ER',30.),('ER',70.),('ER',100.),('NR',50.),('NR',150.),('NR',248.),('NR',269.9)]
 moment=MomentResponse(ROOT/'benchmarks/lz_eft2024_response_20261025');bins=[];inp=''
 for k,e in points:
  m,c=moment.distribution(k,np.array([e]));sd=np.sqrt(np.diag(c[0]));x=m[0,0]+sd[0]*np.linspace(-4,4,17);y=10**(m[0,1]+sd[1]*np.linspace(-4,4,17))
  bins.append(dict(kind=k,energy_keV=e,x_edges=x.tolist(),linear_s2_edges=y.tolist()))
  inp+=f'{k} {e} {len(x)} {len(y)} '+' '.join(map(str,np.r_[x,y]))+'\n'
 (a.output/'mc_bins.json').write_text(json.dumps(bins,indent=2))
 protocol=dict(source_commit=NEST.name,draws_per_point=a.draws,seed=25102502,points=points,
  histogram_L1_tolerance=.05,MC_scope='Exact upstream GetQuanta followed by independent binomial proxy detector; not experimental tail calibration',
  detector=dict(g1=.110,g2=34.5,DPE=.214,SPE=.338,extraction=.70,SE=.35),
  official_reproduction=False,global_pvalue=None,LLM_calls=0)
 (a.output/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
 with (a.output/'mc_histograms.csv').open('x') as h,(a.output/'mc.stderr').open('x') as err:
  subprocess.run([str(binary),'mc','25102502',str(a.draws)],input=inp,text=True,stdout=h,stderr=err,timeout=300).check_returncode()
 manifest=protocol|dict(latents_sha256=sha(a.output/'latents.csv'),mc_sha256=sha(a.output/'mc_histograms.csv'),
  driver_sha256=sha(driver),library_sha256=sha(lib),binary_sha256=sha(binary),command=cmd,
  latent_approximation='Conditional recombination at mean ions, Gaussian residual partition; exact shape integration, not exact all-stage NEST',
  status='generated_not_yet_validated')
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest))
if __name__=='__main__':main()
