"""Bounded NEST quanta simulation for an explicitly approximate 2-D response.

Generates independent quanta MC, not statistical calibration toys. No search.
"""
from pathlib import Path
import argparse
import json
import subprocess
from lz_nest_response import NEST, GCEM, BUILD, parameters, verify_original
from nuclear_density_reference import sha

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--seed',type=int,default=9102026);p.add_argument('--draws',type=int,default=20000)
    a=p.parse_args()
    if not 2000<=a.draws<=100000:raise ValueError('Bounded draws required')
    out=ROOT/a.output;out.mkdir(parents=True,exist_ok=False)
    verify_original(ROOT/'data/lz_round9_nest_20260914/nest_source.zip',NEST.parent)
    verify_original(ROOT/'data/lz_round9_gcem_20260914/gcem.zip',GCEM.parent)
    driver=ROOT/'benchmarks/nest_lz_moments.cpp';binary=out/'nest_lz_moments'
    command=['/usr/bin/clang++','-std=c++17','-O2','-fno-fast-math',
             '-I'+str(NEST/'include/NEST'),'-I'+str(NEST/'include/Detectors'),
             '-I'+str(GCEM/'include'),str(driver),str(BUILD/'libNESTCore.a'),'-o',str(binary)]
    r=subprocess.run(command,capture_output=True,text=True,timeout=60)
    (out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    er,w,nr=parameters()
    requests=[('NR',e) for e in sorted(set(list(range(1,21))+list(range(22,352,2))+list(range(355,701,5))))]
    requests += [('ER',e/2) for e in range(2,401)]
    text=' '.join(map(str,er+w+nr))+'\n'+''.join(f'{k} {e}\n' for k,e in requests)
    (out/'requests.txt').write_text(text)
    protocol=dict(seed=a.seed,draws_per_energy=a.draws,quanta_calls=len(requests)*a.draws,
        source='paper 2609.02823v1 Tables S3/S4/S5; NEST pinned v2.4.5beta',
        unvalidated_proxy='WS2024 fluctuation parameters; no 2026 NR width calibration',
        nr_above_330_keV='explicit model extrapolation; selected contribution must be reported',
        density=2.9,field=97.,A=131,command=command,driver_sha256=sha(driver),
        included_driver_sha256=sha(ROOT/'benchmarks/nest_lz_means.cpp'),library_sha256=sha(BUILD/'libNESTCore.a'),
        calibration_toys=0,llm_calls=0)
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2))
    with (out/'moments.csv').open('x') as f, (out/'stderr.txt').open('x') as err:
        r=subprocess.run([str(binary),str(a.seed),str(a.draws)],input=text,text=True,stdout=f,stderr=err,timeout=180)
    r.check_returncode()
    (out/'manifest.json').write_text(json.dumps(dict(**protocol,moments_sha256=sha(out/'moments.csv'),
        binary_sha256=sha(binary),status='quanta_moments_generated_not_experimentally_validated'),indent=2))
    print(json.dumps(dict(output=str(out),quanta_calls=protocol['quanta_calls'],sha256=sha(out/'moments.csv'))))

if __name__=='__main__':main()
