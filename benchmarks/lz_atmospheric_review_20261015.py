"""Independent finite checks for the atmospheric comparison (no extra fits)."""
from pathlib import Path
import argparse,json
import numpy as np
from scipy.integrate import quad
from scipy.special import logsumexp,xlogy,gammaln,spherical_jn
from dm_discovery.atmospheric_neutrino import load_dune,recoil_rate,flux_integral
from dm_discovery.external_o1 import nuclei
from dm_discovery.lz_2d_approx import MomentResponse,anchor_efficiency
from dm_discovery.lz_ec_measured import LogTensor,normalized
from lz_atmospheric_comparison_20261015 import Run,ROOT,DATA,write

def main(out,run,bank):
    out.mkdir(parents=True,exist_ok=False)
    f=load_dune(DATA/'dune_with_muon_solmin.d');points=np.array([1.,5.,20.,70.,120.,248.,350.,700.])
    direct=[]
    # Independent scalar integration + independently evaluated Helm expression.
    # Shares nuclear assumptions and flux data, not an experimental validation.
    for er in points:
        value=0.
        for iso in nuclei('Xe'):
            m=iso['nuclear_mass_GeV'];a=iso['A'];t=er*1e-6
            lo=max(.01,(t+np.sqrt(t*t+2*m*t))/2)
            ee=np.r_[lo,f.energy_GeV[f.energy_GeV>lo]]
            integ=sum(quad(lambda z: float(f.value(np.exp(z)))*np.exp(z)*(1-t/np.exp(z)-m*t/(2*np.exp(2*z))),
                np.log(aa),np.log(bb),epsabs=1e-12,epsrel=1e-10)[0] for aa,bb in zip(ee[:-1],ee[1:]))
            q=np.sqrt(2*m*t)/.1973269804
            # Same Lewin-Smith convention as the current evaluator.
            c=1.23*a**(1/3)-.60;skin=.9;diff=.52
            rn=np.sqrt(c*c+7*np.pi*np.pi*diff*diff/3-5*skin*skin)
            ff=(3*spherical_jn(1,q*rn)/(q*rn))**2*np.exp(-(q*skin)**2)
            qw=a-54-(1-4*.23857)*54
            value+=iso['nuclei_per_kg']*86400*.3893793721e-27*1e-6*1.1663787e-5**2*m*qw**2/(4*np.pi)*ff*integ
        direct.append(value)
    calc=recoil_rate(f,points);err=abs(calc/np.array(direct)-1)
    np.savetxt(out/'independent_rate.csv',np.c_[points,calc,direct,err],delimiter=',',
        header='recoil_keV,production_kg_day_keV,independent_kg_day_keV,relative_error',comments='')
    checks=[dict(name='independent_rate',maximum=float(max(err)),tolerance=1e-4,passed=bool(max(err)<1e-4))]
    analysis=Run(out/'context',bank)
    from dm_discovery.amplitude_lz_evaluator import load_prepared
    b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    response=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    energy=b['nr_energy']
    for scenario in ('official_anchor','free_normalization','free_spectrum'):
        e=analysis.engine(scenario)
        fit=json.loads((run/scenario/'A14/fit.json').read_text())
        x=np.array([fit['evaluation']['parameters'][n] for n in e.names])
        g=x[[e.index['gain1_z'],e.index['gain2_z']]]
        v=response.kernel('NR',energy,b['x_edges'],b['y_edges'],g1=.110+.002*g[0],g2=34.5+1.1*g[1],order=48,logarithmic=True)
        v=v-logsumexp(v,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(energy))[:,None,None]
        keys=[f'band_{j}' for j in range(4)] if scenario=='free_spectrum' else ['dune_with']
        new=[]
        for j,key in enumerate(keys):
            with np.load(bank/f'{key}.npz') as z:w=z['weights']
            with np.errstate(divide='ignore'):lw=np.log(w)
            logp=logsumexp(v+lw[:,None,None],axis=0);logp-=logsumexp(logp);p=np.exp(logp)
            old=normalized(*e.atmospheric_tensors[j].evaluate(g))[0]
            l1=float(sum(abs(old-p).ravel()));eventerr=float(abs(old.ravel()[analysis.cell]/p.ravel()[analysis.cell]-1))
            checks.append(dict(name='direct_response_'+scenario+'_'+key,L1=l1,event_bin_relative_error=eventerr,
                passed=l1<1e-3 and eventerr<1e-3))
            new.append(LogTensor(np.broadcast_to(logp,(3,3)+logp.shape),2))
        oldnll=e.evaluate(x)['nll'];e.atmospheric_tensors=new;newnll=e.evaluate(x)['nll']
        checks.append(dict(name='direct_response_nll_'+scenario,error=abs(newnll-oldnll),tolerance=1e-3,passed=abs(newnll-oldnll)<1e-3))
    write(out/'checks.json',checks)
    print(json.dumps(checks,indent=2))
    if not all(c['passed'] for c in checks):raise ArithmeticError('Independent review failed')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--run',type=Path,required=True);p.add_argument('--bank',type=Path,required=True);a=p.parse_args();main(a.output,a.run,a.bank)
