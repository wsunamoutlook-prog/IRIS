"""Locate ordinary ER differences without optimizing a detector parameter."""
from pathlib import Path
import hashlib,json
import numpy as np
from scipy.stats import beta
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/lz_calibration_control_20261025'
OLD=ROOT/'benchmarks/lz_non_gaussian_20261025'
def main():
    out=BASE/'configuration_bins_v2';out.mkdir(exist_ok=False)
    with np.load(ROOT/'benchmarks/amplitude_campaign_20261011/moment_baseline.npz') as z:x,y=z['x_edges'],z['y_edges']
    cases={'library_default':OLD/'full_nest_v1/events.csv',**{k:BASE/'configuration_mc_v1'/f'{k}.csv' for k in ('exec_beta','volume','full_s1')}}
    rows=[]
    for case,path in cases.items():
        r=np.genfromtxt(path,delimiter=',',names=True,dtype=None,encoding='utf8');r=r[(r['kind']=='ER')&(r['S1c']>0)&(r['S2c']>0)]
        h=np.histogram2d(r['S1c'],np.log10(r['S2c']),bins=(x,y))[0].astype(int)
        np.save(out/(case+'.npy'),h,allow_pickle=False)
        for flat in (325,385,386,387,442,443,447,498,501,557,888):
            i,j=divmod(flat,len(y)-1);n=int(h[i,j]);N=int(h[i].sum())
            rows.append(dict(case=case,bin=flat,S1_range=x[i:i+2].tolist(),logS2_range=y[j:j+2].tolist(),
                MC_bin_events=n,MC_S1_strip_events=N,conditional_bin_fraction=n/N if N else None,
                status='finite_MC_only' if N else 'insufficient_MC_no_probability_estimate',
                MC_95_interval=[float(beta.ppf(.025,n,N-n+1)) if n else 0.,float(beta.ppf(.975,n+1,N-n)) if n<N else 1.] if N else None))
    meta=dict(rows=rows,inference_tier='synthetic_test',official_reproduction=False,global_pvalue=None,
        interpretation='MC conditional on S1 strip and grid ROI, flat beta spectrum. NOT selected science background PDF; intervals only finite MC error. Zero hits do not establish zero physical probability.',
        purpose='Locate shape differences in previously identified ordinary-ER residual bins, not fit configuration to anomaly',
        sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in cases.values()})
    (out/'summary.json').write_text(json.dumps(meta,indent=2,allow_nan=False)+'\n')
    print(json.dumps([r for r in rows if r['bin'] in (443,498,888)],indent=2))
if __name__=='__main__':main()
