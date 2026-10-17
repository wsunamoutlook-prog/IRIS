"""Independent algebra/numerical audits of the conditional SM comparison."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from lz_sm_comparison_20261015 import (ROOT,Run,write,SCENARIOS,load_prepared,
    MomentResponse,anchor_efficiency,LogTensor,normalized)

def review(out,bank,run=None):
    out.mkdir(parents=True,exist_ok=False);r=Run(out/'context',bank)
    b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline');energy=b['nr_energy']
    response=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010');checks=[]
    for scenario in SCENARIOS:
        e=r.engine(scenario);x=e.initial.copy()
        if run is not None:
            fit=json.loads((run/scenario/'A14/fit.json').read_text());x=np.array([fit['evaluation']['parameters'][n] for n in e.names])
        # Off-boundary gradient test; likelihood points are not optimizer results.
        x[e.index['gain1_z']]=.213;x[e.index['gain2_z']]=-.317
        for name in e.names:
            if name.startswith('neutron_E'):x[e.index[name]]=.13
        f,grad,_,_=e._compute(x);errors=[]
        for j,n in enumerate(e.names):
            # Optimizers return 1e-18 instead of exact zero. Shrinking a central
            # difference to that distance tests subtraction roundoff, not the
            # derivative. Use a second-order one-sided stencil at boundaries.
            h=1e-5*max(1.,abs(x[j]))
            if x[j]-e.lower[j]<2*h or e.upper[j]-x[j]<2*h:
                sign=1. if x[j]-e.lower[j]<2*h else -1.
                xp=x.copy();xpp=x.copy();xp[j]+=sign*h;xpp[j]+=2*sign*h
                num=sign*(-3*f+4*e._compute(xp)[0]-e._compute(xpp)[0])/(2*h)
            else:
                xp=x.copy();xm=x.copy();xp[j]+=h;xm[j]-=h
                num=(e._compute(xp)[0]-e._compute(xm)[0])/(2*h)
            errors.append(abs(num-grad[j])/max(1.,abs(num),abs(grad[j])))
        checks.append(dict(name='gradient_'+scenario,max_scaled_error=float(max(errors)),tolerance=2e-4,passed=bool(max(errors)<2e-4)))
        print(json.dumps(checks[-1]),flush=True)
    settings=[(.213,-.317),(2.13,-1.27)]
    if run is not None:
        for scenario in ('neutron_tagged','neutron_untagged_stress','joint_SM'):
            fit=json.loads((run/scenario/'null/fit.json').read_text())['evaluation']['parameters']
            settings.append((fit['gain1_z'],fit['gain2_z']))
    for gains in settings:
        v=response.kernel('NR',energy,b['x_edges'],b['y_edges'],g1=.110+.002*gains[0],g2=34.5+1.1*gains[1],order=48,logarithmic=True)
        v=v-logsumexp(v,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(energy))[:,None,None]
        for key,t in r.nt.items():
            with np.load(bank/f'{key}.npz') as z:w=z['weights']
            use=w>0;lp=logsumexp(v[use]+np.log(w[use,None,None]),axis=0);lp-=logsumexp(lp)
            p=np.exp(lp);old=normalized(*t.evaluate(gains))[0];l1=float(sum(abs(old-p).ravel()))
            actual=float(p.ravel()[r.cell]);err=float(abs(old.ravel()[r.cell]-actual))
            # Large relative errors in unmeasurably small probabilities stay
            # visible. Material absolute predictions and NLL checked separately.
            rel=err/actual if actual>0 else None
            passed=l1<1e-3 and (err<1e-12 or (rel is not None and rel<1e-3))
            checks.append(dict(name='response_'+key,gains=gains,L1=l1,event_bin_probability=actual,
                event_absolute_error=err,event_relative_error=rel,passed=passed))
    if run is not None:
        for scenario in ('neutron_tagged','neutron_untagged_stress','joint_SM'):
            e=r.engine(scenario)
            for tag in ('null','A14'):
                fit=json.loads((run/scenario/tag/'fit.json').read_text());x=np.array([fit['evaluation']['parameters'][n] for n in e.names]);g=x[[e.index['gain1_z'],e.index['gain2_z']]]
                v=response.kernel('NR',energy,b['x_edges'],b['y_edges'],g1=.110+.002*g[0],g2=34.5+1.1*g[1],order=48,logarithmic=True)
                v=v-logsumexp(v,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(energy))[:,None,None]
                tensors=[]
                for key in r.nt:
                    with np.load(bank/f'{key}.npz') as z:w=z['weights']
                    use=w>0;lp=logsumexp(v[use]+np.log(w[use,None,None]),axis=0);lp-=logsumexp(lp)
                    tensors.append(LogTensor(np.broadcast_to(lp,(3,3)+lp.shape),2))
                old=e.neutron_tensors;e.neutron_tensors=tensors
                err=abs(e.evaluate(x)['nll']-fit['evaluation']['nll']);e.neutron_tensors=old
                checks.append(dict(name='direct_response_NLL_'+scenario+'_'+tag,error=err,tolerance=1e-3,passed=err<1e-3))
    write(out/'checks.json',checks)
    print(json.dumps(dict(checks=len(checks),failed=[c for c in checks if not c['passed']]),indent=2))
    if not all(c['passed'] for c in checks):raise ArithmeticError('SM audit failed; preserve and diagnose')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--bank',type=Path,required=True)
    p.add_argument('--run',type=Path);a=p.parse_args();review(a.output,a.bank,a.run)
