"""Refine low-source-energy gain interpolation; preserve the original bank."""
from pathlib import Path
import argparse,json,shutil
import numpy as np
from scipy.special import logsumexp
from dm_discovery.lz_2d_approx import MomentResponse,anchor_efficiency
from dm_discovery.lz_ec_measured import LogTensor,normalized
from dm_discovery.amplitude_lz_evaluator import load_prepared
from lz_atmospheric_comparison_20261015 import ROOT,write,sha

def refine(source,dest,n):
    shutil.copytree(source,dest)
    m=json.loads((source/'manifest.json').read_text())
    npz=np.load(source/'band_0.npz');w=npz['weights'];use=w>0
    b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline');energy=b['nr_energy'][use]
    r=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    lw=np.log(w[use]);nodes=4*np.cos(np.pi*np.arange(n)/(n-1));rows=[]
    for i,a in enumerate(nodes):
        row=[]
        for j,c in enumerate(nodes):
            v=r.kernel('NR',energy,b['x_edges'],b['y_edges'],g1=.110+.002*a,g2=34.5+1.1*c,order=48,logarithmic=True)
            v=v-logsumexp(v,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(energy))[:,None,None]
            t=logsumexp(v+lw[:,None,None],axis=0);row.append(t-logsumexp(t))
        rows.append(row);print(json.dumps(dict(row=i+1,total=n)),flush=True)
    t=LogTensor(rows,2)
    # New bank; original output and failed review are preserved.
    np.savez_compressed(dest/'band_0.npz',coefficients=t.coefficients,weights=w)
    m['outputs']['band_0.npz']=sha(dest/'band_0.npz')
    m['refinement']=dict(parent_manifest_sha256=sha(source/'manifest.json'),band0_gain_nodes=n,quadrature=48,
        reason='1.1 percent relative interpolation error at event-bin probability 2e-33; zero fit contribution at the old endpoint',
        driver_sha256=sha(Path(__file__)))
    write(dest/'manifest.json',m)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--nodes',type=int,default=13);a=p.parse_args();refine(a.source,a.output,a.nodes)
