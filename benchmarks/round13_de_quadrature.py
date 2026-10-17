"""Independent scalar/adaptive checks of the endpoint-aware DE integrator."""
from pathlib import Path
import argparse,csv,hashlib,json,math
import numpy as np
from scipy.integrate import quad

from dm_discovery.lz_de import DEConfig,DEObjective,ForwardBudget,Journal,decode,DE_EVALUATOR_VERSION
from dm_discovery.physics import XE_ATOMIC_U
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from round12_recast_physics import reference_rate

ROOT=Path(__file__).resolve().parents[1]
CASES=[('fixed_higgsino_1080',[40.20732978607566]),
       ('fixed_higgsino_1080',[117.68880709049438]),
       ('fixed_higgsino_1080',[350.]),
       ('free_isoscalar',[2.754000823499174,346.696341679847])]
TOL=dict(relative_moments=1e-5,absolute_nll=.003)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    (out/'predeclared_protocol.json').write_text(json.dumps(dict(cases=CASES,tolerances=TOL),indent=2)+'\n')
    cfg=DEConfig();obs=cfg.observation;sigma=obs.gaussian_sigma_keV[0]
    factor=obs.exposure_tonne_year*1000*365.25*obs.constant_acceptances[0]
    budget=ForwardBudget(20,Journal(out/'calls.jsonl'));rows=[]
    for i,(model,x) in enumerate(CASES):
        obj=DEObjective(model,cfg,budget,Journal(out/f'case{i}.jsonl'))
        m,d,cp,cn,free=decode(model,x)
        ranges=[];branches=[]
        for atom in XE_ATOMIC_U:
            ma=atom*.93149410242-54*.00051099895;mu=m*ma/(m+ma)
            for v in [(544+232)/299792.458,(544-232)/299792.458]:
                rad=v*v-2*d*1e-6/mu
                if rad>=0:
                    pair=[mu*mu/(2*ma)*(v+sign*math.sqrt(rad))**2*1e6 for sign in [-1,1]]
                    branches.extend(pair)
                    if v==(544+232)/299792.458:ranges.append(pair)
        lo=min(r[0] for r in ranges);hi=max(r[1] for r in ranges)
        breaks=sorted(set([lo,hi,*np.arange(lo,hi,5),*[v for v in branches if lo<v<hi]]))
        def f(e,kind):
            if kind=='count':
                response=.5*(math.erfc((e-obs.roi_high_keV)/(sigma*math.sqrt(2)))
                             -math.erfc((e-obs.roi_low_keV)/(sigma*math.sqrt(2))))
            else:response=math.exp(-.5*((248-e)/sigma)**2)/(math.sqrt(2*math.pi)*sigma)
            return factor*response*reference_rate(e,m,d,cp,cn,cfg.halo)
        reference=[sum(quad(lambda e:f(e,kind),a,b,epsrel=1e-10,epsabs=1e-70,limit=100)[0]
                       for a,b in zip(breaks[:-1],breaks[1:])) for kind in ['count','intensity']]
        actual=obj.moments(x,16,'independent_reference_comparison')
        if free:
            gref=math.hypot(cp,cn);gmin,gmax=cfg.coupling_norm_bounds_GeV_minus2
            alpha=min(max(1/reference[0],(gmin/gref)**2),(gmax/gref)**2)
        else:alpha=1.
        reference_nll=alpha*reference[0]-math.log(alpha*reference[1])
        actual_nll=obj.pack(x,actual,16)['nll']
        errors=[abs(a/r-1) for a,r in zip(actual,reference)]
        rows.append(dict(model=model,mass_GeV=m,splitting_keV=d,actual_count=actual[0],reference_count=reference[0],
            actual_intensity=actual[1],reference_intensity=reference[1],count_relative_error=errors[0],
            intensity_relative_error=errors[1],nll_absolute_error=abs(actual_nll-reference_nll),
            passed=max(errors)<=TOL['relative_moments'] and abs(actual_nll-reference_nll)<=TOL['absolute_nll']))
    with (out/'comparison.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    summary=dict(status='passed' if all(r['passed'] for r in rows) else 'failed',
        inference_tier='synthetic_test',evaluator_version=DE_EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        dataset_hash=digest(dict(cases=CASES,tolerances=TOL,assumptions=obs.model_dump(mode='json'))),
        reference_implementation_sha256=hashlib.sha256((ROOT/'benchmarks/round12_recast_physics.py').read_bytes()).hexdigest(),
        cases=len(rows),forward_calls=budget.used,
        max_relative_moment_error=max(max(r['count_relative_error'],r['intensity_relative_error']) for r in rows),
        max_absolute_nll_error=max(r['nll_absolute_error'] for r in rows),
        scope='Independent trigonometric Helm, Galactic halo quadrature, atom fractions and adaptive integration; common physics assumptions, no new experimental or nuclear accuracy validation',
        global_pvalue=None)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
    return 0 if summary['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
