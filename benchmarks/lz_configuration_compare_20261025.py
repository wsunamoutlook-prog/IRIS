"""Read-only comparison of declared NEST configurations with published curves."""
from pathlib import Path
import csv, hashlib, json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/lz_calibration_control_20261025'
OLD=ROOT/'benchmarks/lz_non_gaussian_20261025'

def main():
    out=BASE/'configuration_comparison_v1';out.mkdir(exist_ok=False)
    ref=OLD/'figure2_reference/curves.csv'
    curves=list(csv.DictReader(ref.open()))
    cases={'library_default':OLD/'full_nest_v1/events.csv',
           **{k:BASE/'configuration_mc_v1'/f'{k}.csv' for k in ('exec_beta','volume','full_s1')}}
    rows=[];rng=np.random.default_rng(25102514)
    for case,path in cases.items():
        a=np.genfromtxt(path,delimiter=',',names=True,dtype=None,encoding='utf8')
        for kind in ('ER','NR'):
            r=a[a['kind']==kind]
            for half in (10.,5.):
                for s1 in (100,200,300,400,500,540):
                    y=np.log10(r['S2c'][(abs(r['S1c']-s1)<half)&(r['S2c']>0)])
                    if len(y)<100:raise ValueError('Insufficient MC in slice')
                    v=dict(mean=float(y.mean()),q10=float(np.quantile(y,.1)),q90=float(np.quantile(y,.9)))
                    boots=[]
                    for _ in range(200):
                        b=rng.choice(y,len(y),replace=True);boots.append([b.mean(),*np.quantile(b,[.1,.9])])
                    se=dict(zip(v,map(float,np.std(boots,axis=0,ddof=1))))
                    row=dict(case=case,kind=kind,S1c=s1,halfwidth=half,n=len(y),values=v,MC_standard_errors=se)
                    reference={}
                    for key in v:
                        rr=[z for z in curves if z['kind']==kind and z['curve']==key]
                        xx=[float(z['S1c']) for z in rr];yy=[float(z['log10S2c']) for z in rr]
                        if not min(xx)<=s1<=max(xx):raise ValueError('No plot extrapolation')
                        reference[key]=float(np.interp(s1,xx,yy))
                    row['reference']=reference;row['errors']={k:v[k]-reference[k] for k in v}
                    row['passed']=all(abs(row['errors'][k])<(.02 if k=='mean' else .03) for k in v)
                    row['CDF_at_reference_lower']=float(np.mean(y<reference['q10']))
                    row['CDF_at_reference_upper']=float(np.mean(y<reference['q90']))
                    rows.append(row)
    summary={}
    for case in cases:
        summary[case]={}
        for kind in ('ER','NR'):
            rr=[z for z in rows if z['case']==case and z['kind']==kind and z['halfwidth']==10]
            summary[case][kind]=dict(passed=sum(r['passed'] for r in rr),points=len(rr),
                max_mean_error=max(abs(r['errors']['mean']) for r in rr),
                max_quantile_error=max(abs(r['errors'][k]) for r in rr for k in ('q10','q90')),
                at_540=rr[-1])
    meta=dict(source_files={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ref,*cases.values()]},
        implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        reference='Published Fig2 mean and 10/90 percentiles; model curves, not independent calibration events',
        selection='positive S2, narrow corrected S1 bins; no waveform/FV science selection',
        volume_geometry_correction='Actual driver radius is 600 mm, uniform r^2 on [0,600^2] mm^2; protocol text r^2<=600mm^2 was a unit typo',
        threshold_scope='Predeclared plot-comparison tolerances, not experimental uncertainties',
        official_reproduction=False,global_pvalue=None,inference_tier='synthetic_test',results=summary)
    for name,obj in [('comparisons.json',rows),('summary.json',meta)]:
        (out/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
    print(json.dumps({c:{k:{t:v for t,v in r.items() if t!='at_540'} for k,r in s.items()} for c,s in summary.items()},indent=2))

if __name__=='__main__':main()
