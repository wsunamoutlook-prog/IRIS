"""Build one immutable EFT2024 moment-response bundle for all four search arms.

Uses upstream quanta moments and keeps the existing conditional detector/EC
approximation. This does not create missing calibration/tail measurements.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import argparse,json,sys,copy
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.special import logsumexp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
from dm_discovery.lz_eft2024 import BUNDLE,MOMENTS,VERSION
from dm_discovery.lz_2d_approx import MomentResponse,anchor_efficiency
from dm_discovery.lz_ec_measured import LogTensor,line_ratio,line_log_kernel
from dm_discovery.f_nuclear import sha
from dm_discovery.schemas import digest
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.f_lz_latest import latest_bank
import lz_ec_measured as legacy


def write(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def node_job(ij):
    i,j=ij;out=ROOT/BUNDLE;r=MomentResponse(ROOT/MOMENTS)
    b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    nodes=4*np.cos(np.pi*np.arange(7)/6);g=(nodes[i],nodes[j])
    path=out/f'gain_{i}_{j}.npz'
    if path.exists():return dict(node=[i,j],resumed=True)
    cfg,inp,_,_,cards=legacy.context()
    values=legacy.ordinary(r,b,cards,g,order=48)
    e=b['nr_energy'];v=r.kernel('NR',e,b['x_edges'],b['y_edges'],g1=.110+.002*g[0],g2=34.5+1.1*g[1],order=48,logarithmic=True)
    v=v-logsumexp(v,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(e))[:,None,None]
    np.save(out/f'node_{i}_{j}.npy',v,allow_pickle=False)
    np.savez_compressed(path,values=values)
    return dict(node=[i,j],resumed=False)


def main():
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=2);p.add_argument('--resume',action='store_true');a=p.parse_args()
    if not 1<=a.workers<=8:raise ValueError('Worker budget')
    out=ROOT/BUNDLE
    files=[MOMENTS+'/moments.csv',MOMENTS+'/manifest.json','data/lz_eft2024_public_20261025/source.json',
           'src/dm_discovery/lz_eft2024.py','src/dm_discovery/lz_2d_approx.py','src/dm_discovery/lz_ec_measured.py',
           'configs/lz_ec_measured_inputs_20261012.json','data/lz_ec_rare_sources_20261012/extracted_inputs.json',
           'benchmarks/lz_ec_measured.py',str(Path(__file__).relative_to(ROOT)),
           'benchmarks/amplitude_campaign_20261011/moment_baseline.npz']
    _,_,_,_,old=latest_bank(ROOT)
    files+=list(old['files'])
    for directory in ('sm_neutron_bank_v1_20261015','atmospheric_bank_v3_20261015'):
        m=json.loads((ROOT/'benchmarks'/directory/'manifest.json').read_text())
        files += ['benchmarks/'+directory+'/manifest.json']+['benchmarks/'+directory+'/'+n for n in m['outputs']]
    inputs={f:sha(ROOT/f) for f in sorted(set(files))}
    contract=dict(version=VERSION,inputs=inputs,scope='Public NEST quanta-moment conditional recast, not full selected PDFs',
        assumptions=['Moment Gaussian/lognormal folding; extreme tails not independently calibrated.',
        'g1=.110+-.002 and g2=34.5+-1.1 from the paper; public card g1=.1104 is not a different independent measurement.',
        'Original anchor efficiency and shared gain convention retained; no new selection covariance.',
        'Density 2.9 g/cm3, field 97 V/cm, A=131, OldW=true; response above calibrated high energy is extrapolated.',
        'AC input unchanged; MSSI conditional convolution, ordinary ER, all EC lines, neutron and atmospheric templates rebuilt.',
        'EC high-charge-ratio .9 remains a declared conditional scenario, not calibrated tail knowledge.',
        'EC v3 K-shell erratum is not a new KK/I125 constraint; L/M numerical auxiliaries unchanged.'],
        official_reproduction=False,global_pvalue=None,quadrature=48)
    if out.exists():
        if not a.resume or json.loads((out/'contract.json').read_text())!=contract:raise ValueError('Existing/changed bundle')
    else:out.mkdir(parents=True);write(out/'contract.json',contract)
    jobs=[(i,j) for i in range(7) for j in range(7)]
    if a.workers==1:
        for ij in jobs:print(json.dumps(node_job(ij)),flush=True)
    else:
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for row in pool.map(node_job,jobs):print(json.dumps(row),flush=True)
    nodes=4*np.cos(np.pi*np.arange(7)/6);qnodes=4*np.cos(np.pi*np.arange(9)/8)
    values=[[np.load(out/f'gain_{i}_{j}.npz')['values'] for j in range(7)] for i in range(7)]
    np.savez_compressed(out/'ordinary.npz',coefficients=LogTensor(values,2).coefficients)
    cfg,inp,b,r_old,cards=legacy.context();r=MomentResponse(ROOT/MOMENTS)
    cfg=copy.deepcopy(cfg);cfg['charge_source']='2503.05679v3 Table4 (2026-10-19); unchanged L/M means/errors; M second error is now explicitly systematic.'
    cfg['public_EFT2024_update']=dict(K_MS_corrected_ratio=.969,K_MS_stat=.004,K_MS_sys=.022,
        applied_as_high_energy_EC_prior=False,reason='Single K capture does not calibrate double-vacancy KK or I125 tail')
    write(out/'measured_config.json',cfg)
    bank,_,_,_,_=latest_bank(ROOT)
    for iso,rows in bank['lines'].items():
        for row in rows:
            dest=out/f'{iso}_{row["mode"]}.npz'
            if dest.exists():continue
            line=next((x for x in inp['ec_lines'][iso] if x['mode']==row['mode']),dict(mode='higher_low',energy_keV=35.5))
            values=[]
            for g1 in nodes:
                axis=[]
                for g2 in nodes:
                    vals=[line_log_kernel(r,line['energy_keV'],line_ratio(r,inp,cfg,iso,line,z,.9),b['x_edges'],b['y_edges'],(g1,g2),order=48)
                          for z in (qnodes if row['shell'] else [0.])]
                    axis.append(vals if row['shell'] else vals[0])
                values.append(axis)
            np.savez_compressed(dest,coefficients=LogTensor(values,3 if row['shell'] else 2).coefficients)
            print(json.dumps(dict(ec=dest.name)),flush=True)
    for kind,folder in (('neutron','sm_neutron_bank_v1_20261015'),('atmospheric','atmospheric_bank_v3_20261015')):
        m=json.loads((ROOT/'benchmarks'/folder/'manifest.json').read_text())
        for name in m['outputs']:
            dest=out/(kind+'_'+name)
            if dest.exists():continue
            with np.load(ROOT/'benchmarks'/folder/name) as z:w=z['weights']
            use=w>0;values=[]
            for i in range(7):
                axis=[]
                for j in range(7):
                    ker=np.load(out/f'node_{i}_{j}.npy',mmap_mode='r')
                    v=logsumexp(ker[use]+np.log(w[use])[:,None,None],axis=0);axis.append(v-logsumexp(v))
                values.append(axis)
            np.savez_compressed(dest,coefficients=LogTensor(values,2).coefficients,weights=w)
    names=[p.name for p in out.iterdir() if p.suffix in ('.npz','.npy') and not p.name.startswith('gain_')]+['measured_config.json']
    manifest=dict(contract,outputs={n:sha(out/n) for n in sorted(names)},moment_manifest=json.loads((ROOT/MOMENTS/'manifest.json').read_text()))
    write(out/'manifest.json',manifest)
    print(json.dumps(dict(status='built_pending_validation',manifest_hash=digest(manifest),files=len(names))),flush=True)

if __name__=='__main__':main()
