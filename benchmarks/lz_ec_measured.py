"""Public-measurement EC analysis, theory and four amplitude cards frozen."""
from pathlib import Path
import argparse,json,time,hashlib
import numpy as np
from scipy.special import logsumexp
from amplitude_lz_campaign import ROOT,sha,write,load_prepared,signal_template,validate_current,interpolate_kernel
from lz_public_conditional import verify_old
from lz_ec_rare import build_spec
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.amplitude_observables import DensityAmplitude,recoil_rate
from dm_discovery.lz_2d_approx import MomentResponse,normalize_template,apply_anchor_efficiency,cevns_recoil_shape,anchor_efficiency
from dm_discovery.lz_ec_measured import LogTensor,MeasuredLikelihood,line_ratio,line_log_kernel,source_decays,VERSION
from dm_discovery.lz_ec_background import _drop_aux
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.schemas import digest

CONFIG=ROOT/'configs/lz_ec_measured_inputs_20261012.json'
INPUT=ROOT/'data/lz_ec_rare_sources_20261012/extracted_inputs.json'
CAMPAIGN=ROOT/'benchmarks/amplitude_campaign_20261011'
OLD=ROOT/'benchmarks/lz_ec_rare_20261012'
IDS=json.loads((OLD/'config.json').read_text())['candidates']
KEYS=['er','neutron','atmo','solar','mssi']+IDS


def context():
    verify_old(CAMPAIGN)
    cfg=json.loads(CONFIG.read_text());inp=json.loads(INPUT.read_text())
    b=load_prepared(CAMPAIGN,'moment_baseline');r=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    cards={cid:DensityAmplitude.model_validate_json(next(CAMPAIGN.rglob(cid+'/amplitude_card.json')).read_text()) for cid in IDS}
    return cfg,inp,b,r,cards


def ordinary(r,b,cards,g,order=24):
    """Frozen response law with common gain changes, no new theory calculation."""
    e=b['nr_energy'];x,y=b['x_edges'],b['y_edges'];g1=.110+.002*g[0];g2=34.5+1.1*g[1]
    erlog=r.kernel('ER',np.arange(1.,200.25,.5),x,y,g1=g1,g2=g2,order=order,logarithmic=True)
    er=logsumexp(erlog,axis=0)
    nrlog=r.kernel('NR',e,x,y,g1=g1,g2=g2,order=order,logarithmic=True)
    # Existing energy-dependent NR acceptance is held fixed; gains change the
    # conditional selected shape. No EC acceptance is borrowed from this model.
    nr,_=apply_anchor_efficiency(nrlog,e,logarithmic=True)
    lnr=nrlog-logsumexp(nrlog,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(e))[:,None,None]
    out=[er]
    w=np.ones(len(e));w[[0,-1]]=.5
    for rate in [np.exp(-e/70),cevns_recoil_shape(e),np.exp(-e)]:
        with np.errstate(divide='ignore'):lw=np.log(w*rate)
        v=logsumexp(lnr+lw[:,None,None],axis=0);out.append(v-logsumexp(v))
    centers=(x[:-1]+x[1:])/2;parts=[]
    for j,c in enumerate(centers):
        lo=np.maximum(x[:-1]-c,0);hi=np.maximum(x[1:]-c,0);scale=150*g1/.110
        t=np.exp(-lo/scale)*(-np.expm1(-(hi-lo)/scale))
        with np.errstate(divide='ignore'):lt=np.log(t)
        parts.append(lt[:,None]+er[j][None,:])
    m=logsumexp(parts,axis=0);out.append(m-logsumexp(m))
    for cid in IDS:
        t=signal_template(cards[cid],b|dict(kernel=nr),.5)
        # Stable fallback logs for bins whose contributions underflow; use the
        # exact equivalent node weights induced by linear energy interpolation.
        ee=np.arange(1.,700.25,.5);ww=np.full(len(ee),.5);ww[[0,-1]]*=.5
        rates=ww*recoil_rate(cards[cid],ee)
        ix=np.minimum(np.searchsorted(e,ee,side='right')-1,len(e)-2)
        a=(ee-e[ix])/(e[ix+1]-e[ix]);agg=np.zeros(len(e))
        np.add.at(agg,ix,rates*(1-a));np.add.at(agg,ix+1,rates*a)
        with np.errstate(divide='ignore'):lw=np.log(agg)
        v=logsumexp(lnr+lw[:,None,None],axis=0);v-=logsumexp(v)
        if abs(np.exp(v)-t['signal']).sum()>1e-12:raise ArithmeticError('Signal summation mismatch')
        out.append(v)
    ans=np.array(out)
    if not np.isfinite(ans).all():raise ArithmeticError('Unresolved response log probability')
    return ans


def contract():
    files=[CONFIG,INPUT,Path(__file__),ROOT/'src/dm_discovery/lz_ec_measured.py',
           ROOT/'benchmarks/lz_2d_response_v1_20261010/moments.csv',ROOT/DEFAULT_ARCHIVE]
    return dict(files={str(p.relative_to(ROOT)):sha(p) for p in files},evaluator_version=EVALUATOR_VERSION)


def prepare(out,ng=7,nq=9,resume=False):
    cfg,inp,b,r,cards=context();c=contract()|dict(ng=ng,nq=nq,radius=4.,keys=KEYS)
    if out.exists():
        if not resume or json.loads((out/'contract.json').read_text())!=c:raise ValueError('Changed/existing bank')
    else:out.mkdir(parents=True);write(out/'contract.json',c)
    nodes=4*np.cos(np.pi*np.arange(ng)/(ng-1));qnodes=4*np.cos(np.pi*np.arange(nq)/(nq-1))
    path=out/'ordinary.npz'
    if not path.exists():
        rows=[]
        for i,a in enumerate(nodes):
            row=[]
            for j,d in enumerate(nodes):
                node=out/f'gain_{i}_{j}.npz'
                if node.exists():
                    with np.load(node) as z:v=z['values']
                else:
                    print(json.dumps(dict(stage='gain_bank',node=[i,j],total=ng*ng)),flush=True)
                    v=ordinary(r,b,cards,(a,d));np.savez_compressed(node,values=v)
                row.append(v)
            rows.append(row)
        tensor=LogTensor(rows,2);np.savez_compressed(path,coefficients=tensor.coefficients)
    # Each EC line has a numerical representation in the actual measured
    # coordinate; no free skewness, width multiplier or broad fraction.
    for high in (.9,.8,1.):
        for iso in ('Xe124','I125'):
            lines=list(inp['ec_lines'][iso])
            if iso=='I125':lines += [dict(mode='higher_low',energy_keV=35.5),dict(mode='higher_high',energy_keV=36.5)]
            for line in lines:
                shell=('M' if line['mode']=='MM' else 'L') if iso=='Xe124' and line['mode'] in ('LL','LM','LN','MM') else None
                dest=out/f'{iso}_{line["mode"]}_{high}.npz'
                if dest.exists():continue
                print(json.dumps(dict(stage='EC_bank',isotope=iso,mode=line['mode'],high=high)),flush=True)
                rows=[]
                for a in nodes:
                    row=[]
                    for d in nodes:
                        vals=[]
                        for z in (qnodes if shell else [0.]):
                            ratio=line_ratio(r,inp,cfg,iso,line,z,high)
                            vals.append(line_log_kernel(r,line['energy_keV'],ratio,b['x_edges'],b['y_edges'],(a,d)))
                        row.append(vals if shell else vals[0])
                    rows.append(row)
                tensor=LogTensor(rows,3 if shell else 2)
                np.savez_compressed(dest,coefficients=tensor.coefficients)
    write(out/'ready.json',dict(status='ready_for_validation',contract_hash=digest(c)))


def load_bank(path,high=.9,other='low'):
    c=json.loads((path/'contract.json').read_text())
    if c['files']!=contract()['files']:raise ValueError('Stale response bank')
    with np.load(path/'ordinary.npz') as z:ordinary_tensor=LogTensor.from_coefficients(z['coefficients'],2)
    inp=json.loads(INPUT.read_text());lines={};files=[path/'ordinary.npz']
    for iso in ('Xe124','I125'):
        ls=list(inp['ec_lines'][iso])
        if iso=='I125':ls+=[dict(mode='higher_'+other)]
        lines[iso]=[]
        for line in ls:
            shell=('M' if line['mode']=='MM' else 'L') if iso=='Xe124' and line['mode'] in ('LL','LM','LN','MM') else None
            p=path/f'{iso}_{line["mode"]}_{high}.npz';files.append(p)
            with np.load(p) as z:t=LogTensor.from_coefficients(z['coefficients'],3 if shell else 2)
            lines[iso].append(dict(tensor=t,shell=shell,mode=line['mode']))
    return dict(ordinary=ordinary_tensor,ordinary_keys=KEYS,lines=lines,
                hash=digest({p.name:sha(p) for p in files}),high=high,other=other)


def make_likelihood(bank,cid,source=True,split=False,corr=0.,gcorr=0.,keep=None):
    cfg,inp,b,r,cards=context()
    # Start from exactly the prior conditional specification, replacing EC
    # raw probabilities in the nonlinear adapter, not adding duplicate PDFs.
    spec=ExperimentSpec.model_validate_json((OLD/'EC_q0p9'/cid/'spec.json').read_text())
    if source:
        d=spec.model_dump(mode='json');_drop_aux(d,{'Xe124'})
        d['assumptions']+=['Xe124 selected rate prior replaced by SR1 half-life and an unmeasured non-ROI survival in [0,1].']
        spec=ExperimentSpec.model_validate(d)
    return MeasuredLikelihood(spec,bank,inp,cfg,cid,source_constraint=source,split_survival=split,
                              correlation=corr,gain_correlation=gcorr,keep=keep),cards[cid]


def save_fit(e,fixed,out,warm=None):
    c=dict(likelihood_hash=e.likelihood_hash,source_hash=source_fingerprint(ROOT),fixed=fixed)
    if out.exists():
        d=json.loads(out.read_text())
        if d['contract']!=c:raise ValueError('Changed completed fit')
        return d
    r=e.profile(fixed,warm=warm);r['contract']=c;write(out,r)
    if not r['converged']:raise ArithmeticError(f'Fit failed {out}: {r["kkt"]}, {r["message"]}')
    return r


def run(bank_path,out):
    validation=validate_current();cfg,inp,b,r,cards=context()
    variants=[
        dict(name='measured_central',source=False,fix_all=True),
        dict(name='measured_profile',source=False),
        dict(name='activity_selection',source=True),
        dict(name='split_selection',source=True,split=True),
        dict(name='correlated_errors',source=True,corr=1.,gcorr=-.8),
        dict(name='I125_other_high',source=True,other='high'),
        dict(name='high_charge_0p8',source=True,high=.8),
        dict(name='high_charge_1p0',source=True,high=1.),
    ]
    c=contract()|dict(source_hash=source_fingerprint(ROOT),variants=variants)
    if out.exists():
        if json.loads((out/'contract.json').read_text())!=c:raise ValueError('Existing changed analysis')
    else:
        out.mkdir(parents=True);write(out/'contract.json',c);write(out/'validation.json',validation);snapshot_sources(ROOT,out)
    rows=[]
    for variant in variants:
        v=dict(variant);name=v.pop('name');fixall=v.pop('fix_all',False)
        bank=load_bank(bank_path,v.pop('high',.9),v.pop('other','low'))
        folder=out/name;folder.mkdir(exist_ok=True);null=None
        for cid in IDS:
            print(json.dumps(dict(stage='profile',variant=name,candidate=cid)),flush=True)
            e,card=make_likelihood(bank,cid,**v)
            fixed={n:0. for n in e.constraint_names} if fixall else {}
            if null is None:null=save_fit(e,fixed|{'signal_strength':0.},folder/'null.json')
            best=save_fit(e,fixed,folder/(cid+'.json'),null['evaluation']['parameters'])
            delta=null['evaluation']['nll']-best['evaluation']['nll']
            if delta < -1e-6:raise ArithmeticError('Alternative worse than null')
            p=best['evaluation']['parameters'];mu=p['signal_strength']
            previous=json.loads((OLD/'EC_q0p9'/cid/'result.json').read_text())
            scale=np.sqrt(mu/previous['selected_signal']) if mu else 0.
            coupl=(previous['g_chi'] if card.elementary else previous['coupling_GeV_minus2'])*scale
            index=(np.searchsorted(b['x_edges'],540.07916)-1)*len(b['y_edges'][:-1])+np.searchsorted(b['y_edges'],3.966964)-1
            xp=np.array([null['evaluation']['parameters'][n] for n in e.names]);_,_,components=e.prediction(xp)
            ec=sum(components[n][index] for n in ('Xe124','I125'))
            row=dict(variant=name,candidate=cid,q0=2*max(0.,delta),selected_signal=mu,coupling=coupl,
                     reference_coupling=previous['g_chi'] if card.elementary else previous['coupling_GeV_minus2'],
                     candidate_EC_null=ec,null_nll=null['evaluation']['nll'],best_nll=best['evaluation']['nll'],
                     measured_parameters={n:p[n] for n in e.names[e.n0:]},best_kkt=best['kkt'],bank_hash=bank['hash'])
            rows.append(row);write(out/'summary.json',dict(status='running',results=rows))
    write(out/'summary.json',dict(status='completed',results=rows,inference_tier='approximate_recast',
        evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),dataset_hash=e.dataset_hash,
        theory_unchanged=True,local_pvalue=None,global_pvalue=None,official_reproduction=False,
        broad_tail_components=0,notes='Conditional measured-nuisance model; high-energy EC distribution and extra selection not calibrated.'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','run']);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bank',type=Path);p.add_argument('--ng',type=int,default=7);p.add_argument('--nq',type=int,default=9)
    p.add_argument('--resume',action='store_true');a=p.parse_args()
    if a.mode=='prepare':prepare(a.output,a.ng,a.nq,a.resume)
    else:run(a.bank,a.output)
