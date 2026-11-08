"""Run finite upstream configuration checks before any science fit."""
from pathlib import Path
import subprocess,json,hashlib
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'benchmarks/lz_calibration_control_20261025'
NEST=ROOT/'data/lz_eft2024_public_20261025/original/nest-541b6430dae6ea289cf110c99f174a9187f7fdee'
GCEM=ROOT/'data/lz_round9_gcem_20260914/original/gcem-a20b0fc0206ff7d99a96fe4afdfe8205b01c8220/include'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=B/'configuration_mc_v1';out.mkdir(parents=True,exist_ok=False)
 driver=ROOT/'benchmarks/nest_configuration_audit_20261025.cpp';lib=ROOT/'.runtime/nest-eft2024-20261025/build/libNESTCore.a';binary=out/'nest_config'
 cmd=['/usr/bin/clang++','-std=c++17','-O2','-fno-fast-math','-I'+str(NEST/'include/NEST'),'-I'+str(NEST/'include/Detectors'),'-I'+str(GCEM),str(driver),str(lib),'-o',str(binary)]
 r=subprocess.run(cmd,capture_output=True,text=True,timeout=90);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 cases=[('exec_beta',25102511,200000),('volume',25102512,200000),('full_s1',25102513,100000)]
 protocol=dict(cases=cases,source_commit='541b6430dae6ea289cf110c99f174a9187f7fdee',driver_sha256=sha(driver),library_sha256=sha(lib),
  cases_meaning=dict(exec_beta='ER skew=0 as in public execNEST; central position; S1 Parametric',volume='Library ER skew default=-999; uniform r^2<=600mm^2,z200..1300mm; S1 Parametric',full_s1='ER skew=0; central position; S1 Full'),
  common='S2 Full; no waveform cuts; true=reconstructed position; corrected S1c/S2c; no abs of invalid flags; field97 density2.9',
  tolerance=dict(mean_abs_logS2=.02,quantile_abs_logS2=.03),reference='Original Fig2 10/90 definition; do not refit model to curves',
  not_independent_experiment=True,official_reproduction=False,global_pvalue=None,used_to_optimize_anomaly=False)
 (out/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
 def run(row):
  name,seed,n=row
  with (out/f'{name}.csv').open('x') as f,(out/f'{name}.stderr').open('x') as e:
   subprocess.run([str(binary),name,str(seed),str(n)],stdout=f,stderr=e,timeout=900).check_returncode()
  return dict(case=name,events=2*n,sha256=sha(out/f'{name}.csv'))
 with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(run,cases))
 (out/'manifest.json').write_text(json.dumps(dict(protocol=protocol,outputs=results),indent=2)+'\n')
 print(json.dumps(results,indent=2))
if __name__=='__main__':main()
