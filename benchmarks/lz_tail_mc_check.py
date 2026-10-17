"""Independent, bounded NEST MC check of a fixed ER tail neighborhood.

Validates an implementation-level proxy only. Neither LZ tail calibration nor
null-hypothesis/significance toys. The region is fixed before these MC draws.
"""
from pathlib import Path
import argparse,csv,json,hashlib,subprocess,shutil
import numpy as np
from scipy.stats import beta
from lz_2d_fixed_model import write,ROOT
from dm_discovery.lz_response_latent import LatentResponse
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    out=ROOT/a.output;out.mkdir(exist_ok=False,parents=True)
    data=ROOT/'benchmarks/lz_latent_response_v1_20261010'
    r=LatentResponse(data);binary=data/'nest_lz_latents';manifest=json.loads((data/'manifest.json').read_text())
    if sha(binary)!=manifest['binary_sha256']:raise ValueError('Independent MC binary hash mismatch')
    energy=[70.,75.,80.];draws=1000000;seed=10102027
    write(out/'protocol.json',dict(energies_keV=energy,draws_per_point=draws,seed=seed,
        region=dict(S1c=[500.,600.],log10S2c=[3.85,4.15]),
        comparison='Exact binomial (Clopper-Pearson) 99.9 percent probability interval per energy; normal pull diagnostic only.',
        minimum_expected_count=20,quanta_calls=draws*len(energy),significance_toys=0,
        inference_tier='approximate_recast',evaluator_version=EVALUATOR_VERSION,
        source_hash=source_fingerprint(ROOT),binary_sha256=sha(binary),
        independent_MC_driver_sha256=manifest['driver_sha256'],
        limitations='No experimental calibration; broad tail neighborhood, not pointwise 6-sigma leakage.'))
    inp=(data/'mc.input').read_text().splitlines()[0]+'\n'
    for e in energy:inp+=f'ER {e} 2 2 500 600 {10**3.85} {10**4.15}\n'
    (out/'mc.input').write_text(inp);shutil.copy2(__file__,out/Path(__file__).name)
    with (out/'mc.csv').open('x') as stdout,(out/'mc.stderr').open('x') as stderr:
        subprocess.run([str(binary),'mc',str(seed),str(draws)],input=inp,text=True,
                       stdout=stdout,stderr=stderr,timeout=180).check_returncode()
    with (out/'mc.csv').open() as f:rows=list(csv.DictReader(f))
    result=[]
    for e in energy:
        count=next(int(x['count']) for x in rows if float(x['energy_keV'])==e and x['xbin']=='1' and x['ybin']=='1')
        expected=draws*float(r.kernel('ER',[e],[500,600],[3.85,4.15],order=48).sum())
        low=draws*beta.ppf(.0005,count,draws-count+1) if count else 0.
        high=draws*beta.ppf(.9995,count+1,draws-count) if count<draws else float(draws)
        result.append(dict(energy_keV=e,mc_count=count,predicted_count=expected,binomial_99p9_expected_count_interval=[low,high],
            diagnostic_pull=(count-expected)/np.sqrt(expected),passed=expected>=20 and low<=expected<=high))
    write(out/'summary.json',dict(results=result,all_passed=all(x['passed'] for x in result),
        quanta_calls=draws*len(energy),mc_sha256=sha(out/'mc.csv'),response_hash=r.sha256,
        inference_tier='approximate_recast',evaluator_version=EVALUATOR_VERSION,
        source_hash=source_fingerprint(ROOT),experimental_validation=False,local_pvalue=None,global_pvalue=None))
    print((out/'summary.json').read_text())

if __name__=='__main__':main()
