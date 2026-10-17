"""Independent finite numerical and selection audit of the EC profiles."""
from pathlib import Path
import argparse,copy,csv,json
import numpy as np
from scipy.special import gammaln,xlogy
import lz_ec_measured as run
from amplitude_lz_campaign import ROOT,sha,write
from dm_discovery.search import source_fingerprint
from dm_discovery.lz_ec_measured import line_ratio,line_log_kernel,source_decays

def read_fit(folder,name):
    p=folder/(name+'.json')
    for q in [p]+[p.with_name(p.stem+f'_attempt{i}.json') for i in (2,3,4,5)]:
        if q.exists():
            d=json.loads(q.read_text())
            if d.get('converged'):return d,q
    raise ValueError('Missing converged fit '+str(p))

def setup(bank_path,variant,cid,keep=None):
    v=dict(variant);v.pop('name');v.pop('fix_all',None)
    bank=run.load_bank(bank_path,v.pop('high',.9),v.pop('other','low'))
    return run.make_likelihood(bank,cid,keep=keep,**v)[0]

def independent_nll(e,x):
    mu,_,_=e.prediction(x);b=e.base;r=x[b.aux_indices]-b.aux_observation
    a=.5*r@b.aux_precision@r+b.aux_constant
    r=b.linear_A@x[:e.n0]-b.linear_observation;a+=.5*r@b.linear_precision@r+b.linear_constant
    z=x[e.cindices];a+=.5*z@np.linalg.solve(e.cov,z)+e.aux_constant
    m,n=mu[e.keep],e.counts[e.keep]
    return float(np.sum(m-xlogy(n,m)+gammaln(n+1))+a)

class Exact:
    def __init__(self,value,d):self.value=value;self.d=d
    def evaluate(self,z):return self.value,np.zeros((self.d,)+self.value.shape)

def exact_evaluation(e,x,context):
    cfg,inp,b,r,cards=context;g=[x[e.index[n]] for n in ('gain1_z','gain2_z')]
    original=e.bank;bank=copy.deepcopy(original)
    ordinary=np.exp(run.ordinary(r,b,cards,g,order=48));bank['ordinary']=Exact(ordinary,2)
    max_l1=0.;old,_=original['ordinary'].evaluate(g)
    for i in range(len(old)):
        max_l1=max(max_l1,float(abs(old[i]/old[i].sum()-ordinary[i]/ordinary[i].sum()).sum()))
    for iso in bank['lines']:
        specs=list(inp['ec_lines'][iso])
        if iso=='I125':specs+=[dict(mode='higher_'+bank['other'],energy_keV=35.5 if bank['other']=='low' else 36.5)]
        for item,olditem,line in zip(bank['lines'][iso],original['lines'][iso],specs):
            z=x[e.index[item['shell']+'_z']] if item['shell'] else 0.
            q=line_ratio(r,inp,cfg,iso,line,z,bank['high'])
            val=np.exp(line_log_kernel(r,line['energy_keV'],q,b['x_edges'],b['y_edges'],g,order=96))
            prev,_=olditem['tensor'].evaluate(g+([z] if item['shell'] else []))
            max_l1=max(max_l1,float(abs(prev/prev.sum()-val/val.sum()).sum()))
            item['tensor']=Exact(val,3 if item['shell'] else 2)
    before=e._compute(x)[0];oldmu,_,oldc=e.prediction(x)
    try:
        # Keep the same central reference acceptance! It is a source-rate
        # convention and must not be renormalized at a fitted response point.
        e.bank=bank;after=e._compute(x)[0];newmu,_,newc=e.prediction(x)
    finally:e.bank=original
    index=(np.searchsorted(b['x_edges'],540.07916)-1)*(len(b['y_edges'])-1)+np.searchsorted(b['y_edges'],3.966964)-1
    ec0=sum(oldc[n][index] for n in ('Xe124','I125'));ec1=sum(newc[n][index] for n in ('Xe124','I125'))
    return dict(interpolated_nll=before,exact_nll=after,delta_nll=after-before,max_template_L1=max_l1,
                candidate_ec_interpolated=float(ec0),candidate_ec_exact=float(ec1),candidate_ec_relative_error=float(ec0/ec1-1),
                max_count_abs_error=float(abs(oldmu-newmu).max()),
                passed=bool(abs(after-before)<1e-3 and max_l1<1e-3 and abs(ec0/ec1-1)<.01))

def details(e,x,b):
    _,_,components=e.prediction(x);sl=e.base.slices['science']
    xx=(b['x_edges'][:-1]+b['x_edges'][1:])/2;yy=(b['y_edges'][:-1]+b['y_edges'][1:])/2
    mask=(xx[:,None]>=450)&(yy[None,:]<=4)
    index=(np.searchsorted(b['x_edges'],540.07916)-1)*(len(yy))+np.searchsorted(b['y_edges'],3.966964)-1
    raw,_=e._ec(x);p=dict(zip(e.names,map(float,x)))
    h=e.config['Xe124']['half_life_1e22yr']+np.hypot(.14,.05)*p.get('half_life_z',0)
    return dict(parameters=p,source_decays=source_decays(e.config,h),ec_raw_roi_probability={n:float(v.sum()) for n,v in raw.items()},
        selected_counts={n:float(c[sl].sum()) for n,c in components.items() if not n.startswith('er_')},
        candidate_cell={n:float(c[sl][index]) for n,c in components.items() if not n.startswith('er_')},
        known_event_window_counts={n:float(c[sl][mask.ravel()].sum()) for n,c in components.items() if not n.startswith('er_')},
        observed_in_window=int(e.counts[sl][mask.ravel()].sum()),window='S1c>=450 phd, log10(S2c)<=4; chosen with event already known',
        response_condition='Fixed moment distribution, no width or broad-tail parameters; these are not empirical leakage limits.')

def checks(bank_path,out,dest):
    dest.mkdir(exist_ok=True);context=run.context();cfg,inp,b,r,cards=context
    contract=json.loads((out/'contract.json').read_text());variants=contract['variants']
    audit=dict(source_hash=source_fingerprint(ROOT),driver_hash=sha(__file__),checks=[],nulls={})
    for v in variants:
        folder=out/v['name']
        for cid in ['null']+run.IDS:
            e=setup(bank_path,v,run.IDS[0] if cid=='null' else cid);fit,p=read_fit(folder,cid)
            x=np.array([fit['evaluation']['parameters'][n] for n in e.names])
            delta=e._compute(x)[0]-independent_nll(e,x)
            rec=dict(variant=v['name'],candidate=cid,nll_independent_error=delta,kkt=fit['kkt'],file=str(p))
            if cid=='null':audit['nulls'][v['name']]=details(e,x,b)
            if cid=='null' or v['name']=='activity_selection':
                print(json.dumps(dict(stage='exact_endpoint',variant=v['name'],candidate=cid)),flush=True)
                rec['response']=exact_evaluation(e,x,context)
            rec['passed']=bool(abs(delta)<1e-8 and fit['kkt']<=5e-5 and rec.get('response',dict(passed=True))['passed'])
            audit['checks'].append(rec);write(dest/'checks.json',audit)
    v=next(v for v in variants if v['name']=='activity_selection');e=setup(bank_path,v,run.IDS[0])
    f,_=read_fit(out/v['name'],'null');x=.98*np.array([f['evaluation']['parameters'][n] for n in e.names])+.02*e.initial
    g=e._compute(x)[1];gr=[]
    for j,n in enumerate(e.names):
        h=1e-5*max(1,abs(x[j]));xp=x.copy();xm=x.copy();xp[j]+=h;xm[j]-=h
        num=(independent_nll(e,xp)-independent_nll(e,xm))/(2*h)
        gr.append(dict(parameter=n,analytic=float(g[j]),finite_difference=num,error=abs(num-g[j]),passed=bool(abs(num-g[j])<2e-4*(1+abs(num)))))
    audit['gradient']=gr
    history=json.loads((ROOT/'benchmarks/lz_ec_measured_before_20261012/history_hashes.json').read_text())
    audit['historical_files_checked']=len(history);audit['history_unchanged']=all(sha(ROOT/p)==h for p,h in history.items())
    audit['status']='passed' if all(z['passed'] for z in audit['checks']+gr) and audit['history_unchanged'] else 'failed'
    write(dest/'checks.json',audit)

def diagnostics(bank_path,out,dest):
    dest.mkdir(exist_ok=True);context=run.context();cfg,inp,b,r,cards=context
    v=dict(name='activity_selection',source=True);records=[]
    for cid in ['null','r1_constant_delta350','r2_q2_elastic']:
        e=setup(bank_path,v,run.IDS[0] if cid=='null' else cid);old,_=read_fit(out/v['name'],cid)
        x=np.array([old['evaluation']['parameters'][n] for n in e.names]);start=.8*x+.2*e.initial
        fixed={'signal_strength':0.} if cid=='null' else {}
        p=dest/(cid+'_restart.json')
        if p.exists():f=json.loads(p.read_text())
        else:
            f=e.profile(fixed,warm=dict(zip(e.names,start)));write(p,f)
        if not f['converged']:
            p=dest/(cid+'_restart2.json')
            if p.exists():f=json.loads(p.read_text())
            else:f=e.profile(fixed,warm=f['evaluation']['parameters']);write(p,f)
        difference=f['evaluation']['nll']-old['evaluation']['nll']
        records.append(dict(kind='restart',candidate=cid,converged=f['converged'],delta_nll=difference,passed=bool(f['converged'] and abs(difference)<1e-3)))
    # Diagnostic leave-window-out check; not a blinded control construction.
    e=setup(bank_path,v,run.IDS[0]);xx=(b['x_edges'][:-1]+b['x_edges'][1:])/2;yy=(b['y_edges'][:-1]+b['y_edges'][1:])/2
    mask=(xx[:,None]>=450)&(yy[None,:]<=4);keep=np.ones(len(e.counts),bool);keep[e.base.slices['science']]=~mask.ravel()
    m=setup(bank_path,v,run.IDS[0],keep=keep);old,_=read_fit(out/v['name'],'null');p=dest/'masked_null.json'
    if p.exists():f=json.loads(p.read_text())
    else:f=m.profile({'signal_strength':0.},warm=old['evaluation']['parameters']);write(p,f)
    if not f['converged']:
        p=dest/'masked_null2.json'
        if p.exists():f=json.loads(p.read_text())
        else:f=m.profile({'signal_strength':0.},warm=f['evaluation']['parameters']);write(p,f)
    x=np.array([f['evaluation']['parameters'][n] for n in m.names])
    records.append(dict(kind='known_window_mask',converged=f['converged'],passed=f['converged'],prediction=details(m,x,b),
                        exact_response=exact_evaluation(m,x,context)))
    write(dest/'diagnostics.json',dict(status='passed' if all(r['passed'] for r in records) else 'failed',records=records,
        source_hash=source_fingerprint(ROOT),driver_hash=sha(__file__),masked_inference='diagnostic approximate_recast; no blinded or calibrated significance'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['checks','diagnostics']);p.add_argument('--bank',type=Path,required=True);p.add_argument('--results',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();(checks if a.mode=='checks' else diagnostics)(a.bank,a.results,a.output)
