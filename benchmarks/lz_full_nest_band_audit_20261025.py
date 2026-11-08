"""Direct public-NEST detector check; no tuning or science likelihood fit.

The additional 15.865/84.135% comparison is an exploratory convention check,
motivated by an approximately 1.28 width ratio after the predeclared test failed.
It does NOT replace the paper's stated 10/90% definition or certify its tails.
"""
from pathlib import Path
import argparse,csv,hashlib,json
import numpy as np
from scipy.special import ndtr

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/lz_non_gaussian_20261025'
def write(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False)
 events=BASE/'full_nest_v1/events.csv';ref=BASE/'figure2_reference/curves.csv'
 protocol=dict(source='unchanged public EFT2024 NEST GetQuanta/GetS1/GetS2',
  source_commit='541b6430dae6ea289cf110c99f174a9187f7fdee',events_sha256=sha(events),reference_sha256=sha(ref),
  driver_sha256=sha(ROOT/'benchmarks/nest_eft2024_latents.cpp'),seed=25102503,
  geometry='x=y=0,z=750 mm; true=reconstructed position; field97 V/cm; density2.9; OldW=true',
  spectrum='flat ER1..200 keV; flat NR1..330 keV; 300000 each',
  selection='positive S1c/S2c only; no science ROI, FV averaging or analysis cuts',
  S1_halfwidths=[10.,5.],S1_centers=[100,200,300,400,500,540],
  original_comparison='mean,10/90th percentiles; abs logS2 tolerances .02,.03',
  exploratory_comparison='standard-normal one-sigma percentiles 15.8655/84.1345%; NOT a correction of the published caption',
  bootstrap_seed=25102504,bootstrap_replicates=200,
  inference_tier='synthetic_test',official_reproduction=False,global_pvalue=None)
 write(a.output/'protocol.json',protocol)
 raw=np.genfromtxt(events,delimiter=',',names=True,dtype=None,encoding='utf8');curves=list(csv.DictReader(ref.open()));rng=np.random.default_rng(protocol['bootstrap_seed'])
 rows=[];invalid={};probs=[.1,.5,.9,float(ndtr(-1)),float(ndtr(1))]
 for kind in ('ER','NR'):
  r=raw[raw['kind']==kind];invalid[kind]=int(np.sum((r['S1c']<=0)|(r['S2c']<=0)))
  for half in protocol['S1_halfwidths']:
   for x in protocol['S1_centers']:
    ys=np.log10(r['S2c'][(abs(r['S1c']-x)<half)&(r['S2c']>0)])
    qq=np.quantile(ys,probs);q=dict(zip(('q10','median','q90','q16','q84'),map(float,qq)));q['mean']=float(ys.mean())
    boot=[]
    for _ in range(protocol['bootstrap_replicates']):
     z=rng.choice(ys,len(ys),replace=True);boot.append([z.mean(),*np.quantile(z,probs)])
    se=dict(zip(('mean','q10','median','q90','q16','q84'),map(float,np.std(boot,axis=0,ddof=1))))
    row=dict(kind=kind,S1c=x,halfwidth=half,n=len(ys),**q,bootstrap_se=se)
    for key in ('mean','q10','q90'):
     rr=[z for z in curves if z['kind']==kind and z['curve']==key];xx=[float(z['S1c']) for z in rr];yy=[float(z['log10S2c']) for z in rr]
     if not min(xx)<=x<=max(xx):raise ValueError('No plot extrapolation')
     row['reference_'+key]=float(np.interp(x,xx,yy));row['error_'+key]=q[key]-row['reference_'+key]
    row['error_q16_vs_published_lower']=q['q16']-row['reference_q10']
    row['error_q84_vs_published_upper']=q['q84']-row['reference_q90']
    row['published_percentile_test_passed']=bool(abs(row['error_mean'])<.02 and abs(row['error_q10'])<.03 and abs(row['error_q90'])<.03)
    row['empirical_CDF_at_published_lower']=float(np.mean(ys<row['reference_q10']))
    row['empirical_CDF_at_published_upper']=float(np.mean(ys<row['reference_q90']))
    rows.append(row)
 write(a.output/'comparisons.json',rows)
 summary=dict(protocol,generated_events=len(raw),invalid_response_flags=invalid,models_changed=False,
  results={k:dict(central_passes=sum(z['published_percentile_test_passed'] for z in rows if z['kind']==k and z['halfwidth']==10),points=6,
   max_abs_mean_error=max(abs(z['error_mean']) for z in rows if z['kind']==k and z['halfwidth']==10),
   max_abs_10_90_error=max(abs(z[key]) for z in rows if z['kind']==k and z['halfwidth']==10 for key in ('error_q10','error_q90')),
   max_abs_exploratory_16_84_error=max(abs(z[key]) for z in rows if z['kind']==k and z['halfwidth']==10 for key in ('error_q16_vs_published_lower','error_q84_vs_published_upper')),
   max_binwidth_change=max(abs(z[key]-next(v for v in rows if v['kind']==k and v['S1c']==z['S1c'] and v['halfwidth']==5)[key]) for z in rows if z['kind']==k and z['halfwidth']==10 for key in ('mean','q10','q90')))
   for k in ('ER','NR')},
  conclusion='Public upstream detector simulation tested; unresolved band-percentile convention. No extreme-tail or selected likelihood validation.')
 write(a.output/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
