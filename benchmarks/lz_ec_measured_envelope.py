"""Finite auxiliary-error envelope, conditional on the unvalidated tail law.

z^T C^-1 z + z_Irate^2 <= 4 is a declared error-budget diagnostic, NOT a
95% confidence region. Two starting points do not prove a global maximum.
No science-bin likelihood is used here and no tail width is varied.
"""
from pathlib import Path
import argparse,json
import numpy as np
from scipy.optimize import minimize,nnls
import lz_ec_measured as run
from lz_ec_measured_review import exact_evaluation
from amplitude_lz_campaign import sha,write
from dm_discovery.search import source_fingerprint

def main(bank_path,out):
    if out.exists():raise ValueError('Preserve existing envelope')
    context=run.context();cfg,inp,b,r,cards=context;records=[]
    for high in (.8,.9,1.):
        e,_=run.make_likelihood(run.load_bank(bank_path,high),run.IDS[0]);x0=e.initial.copy()
        for c in e.spec.components:
            if c.name not in ('Xe124','I125'):x0[e.index[c.normalization]]=0.
        x0[e.index['Xe124']]=1.;x0[e.index['I125']]=1.;x0[e.index['extra_survival']]=1.
        jI=e.index['I125'];ai=list(e.base.spec.auxiliary.names).index('I125')
        sig=np.sqrt(e.base.spec.auxiliary.covariance[ai][ai]);inds=np.r_[e.cindices,jI];scales=np.r_[np.ones(len(e.cindices)),sig]
        precision=np.zeros((len(inds),len(inds)));precision[:-1,:-1]=e.precision;precision[-1,-1]=1.
        sl=e.base.slices['science'];xx=(b['x_edges'][:-1]+b['x_edges'][1:])/2;yy=(b['y_edges'][:-1]+b['y_edges'][1:])/2
        masks={'window':((xx[:,None]>=450)&(yy[None,:]<=4)).ravel(),'cell':np.zeros(len(xx)*len(yy),bool)}
        masks['cell'][(np.searchsorted(b['x_edges'],540.07916)-1)*len(yy)+np.searchsorted(b['y_edges'],3.966964)-1]=True
        def decode(z):
            x=x0.copy();x[inds]=scales*z;x[jI]+=1.;return x
        for name,mask in masks.items():
            calls=0
            def objective(z):
                nonlocal calls
                calls+=1
                if calls>5000:raise RuntimeError('Finite envelope budget exhausted')
                mu,jac,_=e.prediction(decode(z));value=mu[sl][mask].sum();der=jac[sl][mask].sum(axis=0)[inds]*scales
                return -np.log(value),-der/value
            origin=np.zeros(len(inds));_,g=objective(origin)
            seeds=[origin,-g/np.linalg.norm(g)]
            for seed,z0 in enumerate(seeds):
                res=minimize(objective,z0,jac=True,method='SLSQP',bounds=[(-2.,2.)]*len(inds),
                    constraints=[dict(type='ineq',fun=lambda z:4-z@precision@z,jac=lambda z:-2*precision@z)],
                    options=dict(maxiter=500,ftol=1e-12))
                value,gradient=objective(res.x);radius=float(res.x@precision@res.x);normal=-2*precision@res.x
                multiplier=nnls(normal[:,None],gradient)[0];kkt=float(abs(gradient-normal*multiplier[0]).max())
                # Exact endpoint check is confined to EC kernels. Full event
                # NLL is undefined here because other components were removed.
                x=decode(res.x);gain=[x[e.index[n]] for n in ('gain1_z','gain2_z')];raw={}
                for iso,items in e.bank['lines'].items():
                    lines=list(inp['ec_lines'][iso]);fractions=np.array([l['branch_fraction'] for l in lines])
                    if iso=='I125':
                        lines+=[dict(mode='higher_low',energy_keV=35.5)]
                        fractions=np.array(cfg['I125']['fractions'])+np.array(cfg['I125']['errors'])*x[[e.index[n] for n in ('IK_z','IL_z','IM_z')]]
                        fractions=np.r_[fractions,1-fractions.sum()]
                    vals=[]
                    for line,item in zip(lines,items):
                        z=x[e.index[item['shell']+'_z']] if item['shell'] else 0.
                        q=run.line_ratio(r,inp,cfg,iso,line,z,high)
                        val=np.exp(run.line_log_kernel(r,line['energy_keV'],q,b['x_edges'],b['y_edges'],gain,order=96))
                        vals.append(val.ravel()[mask].sum())
                    raw[iso]=float(fractions@vals)
                half=cfg['Xe124']['half_life_1e22yr']+np.hypot(.14,.05)*x[e.index['half_life_z']]
                icount=sum(next(c for c in e.spec.components if c.name=='I125').expected_counts['science'])
                exact=run.source_decays(cfg,half)*raw['Xe124']+icount*x[jI]*raw['I125']/e.ec_reference_acceptance['I125']
                prediction=float(np.exp(-value));error=prediction/exact-1
                row=dict(high_charge_ratio=high,region=name,seed=seed,optimizer_success=bool(res.success),kkt=kkt,
                         expected_ec=prediction,exact_ec=exact,relative_error=error,aux_pull_squared=radius,
                         parameters=dict(zip(e.names,map(float,x))),objective_calls_so_far=calls,
                         passed=bool(res.success and kkt<1e-5 and radius<=4+1e-8 and abs(error)<.01))
                records.append(row);print(json.dumps({k:row[k] for k in ('high_charge_ratio','region','seed','expected_ec','kkt','passed')}),flush=True)
                write(out,dict(status='running',records=records))
    write(out,dict(status='passed' if all(v['passed'] for v in records) else 'failed',records=records,
        source_hash=source_fingerprint(run.ROOT),driver_hash=sha(__file__),broad_tail_components=0,
        interpretation='Auxiliary pull radius 2, survival=1, fixed moment law; conditional locally optimized envelope, NOT a calibrated confidence upper limit or global maximum proof.',
        high_energy_ratios='0.8/0.9/1.0 are three pre-existing conditional assumptions, not a measured interval.'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--bank',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();main(a.bank,a.output)
