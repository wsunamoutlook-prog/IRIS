"""Finite paired neutron/SM audit using frozen LZ observations and DM spectra."""
from pathlib import Path
import argparse,copy,csv,json,time
import numpy as np
from scipy.integrate import quad
from scipy.special import logsumexp,xlogy,gammaln
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.neutron_elastic import load_natural,response_weights,ABUNDANCE,VERSION as N_VERSION
from dm_discovery.sm_alternatives import SMAlternativesLikelihood
from dm_discovery.atmospheric_likelihood import AtmosphericLikelihood
from dm_discovery.lz_ec_measured import LogTensor,MeasuredLikelihood,normalized
from dm_discovery.f_lz_latest import latest_bank,KEY,kernel_contract
from dm_discovery.lz_ec_background import _drop_aux,_parameter,_component
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.lz_2d_approx import MomentResponse,anchor_efficiency
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.f_nuclear import sha
from lz_atmospheric_comparison_20261015 import write,ROOT,ARCHIVE,LABELS

DATA=ROOT/'data/sm_alternatives_20261015'
KERNEL=ROOT/'benchmarks/f_signal_kernels_20261013'
ATMO=ROOT/'benchmarks/atmospheric_bank_v3_20261015'
OLD=ROOT/'logs/sm_alternatives_before_20261015/preservation.json'
ENERGIES=[.5,1.,2.,4.,6.,8.,10.,14.,20.]
VERSION='sm-comparison-1.0.0'

def preserved():
    files=json.loads(OLD.read_text())
    for p,h in files.items():
        if p=='src/dm_discovery/__init__.py' or p=='logs/validation_summary.json':continue
        if sha(ROOT/p)!=h:raise ValueError('Historical physics/input changed: '+p)
    return files

def prepare(out):
    out.mkdir(parents=True,exist_ok=False);preserved()
    raw=json.loads((DATA/'neutron_data_manifest.json').read_text())
    for row in raw['rows']:
        if sha(DATA/row['file'])!=row['sha256']:raise ValueError('Neutron raw-data hash mismatch')
    es=load_natural(DATA);b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    energy=b['nr_energy'];km=json.loads((KERNEL/'manifest.json').read_text())
    if km['contract']!=kernel_contract(ROOT):raise ValueError('Changed detector law')
    for name,h in km['hashes'].items():
        if sha(KERNEL/name)!=h:raise ValueError('Changed shared kernel')
    angular=[]
    for e in es:
        nodes=np.unique(np.r_[.5,e.angular_energy[(e.angular_energy>=5e5)&(e.angular_energy<=2e7)]/1e6])
        # Each interpolated coefficient vector is a convex combination of its
        # endpoints. Exact polynomial extrema at every endpoint certify sign.
        mins=[e.angular_minimum(k) for k in nodes]
        if min(mins)<0:raise ArithmeticError('Negative ENDF angular distribution')
        angular.append(dict(A=e.A,minimum=min(mins),incident_nodes=len(nodes)))
    weights={};audit={}
    for i,k in enumerate(ENERGIES):
        key=f'E{i}';w=response_weights(es,k,energy,20);w2=response_weights(es,k,energy,12)
        err=float(np.sum(abs(w-w2))/sum(w))
        ref=sum(ABUNDANCE[e.A]*quad(lambda t:float(e.differential(k,np.array(t))),
                energy[0],min(energy[-1],e.endpoint(k)),epsabs=1e-10,epsrel=1e-10)[0] for e in es)
        err2=abs(w.sum()/ref-1)
        if max(err,err2)>1e-4:raise ArithmeticError('Neutron quadrature not converged')
        sigma=sum(ABUNDANCE[e.A]*e.sigma(k) for e in es)
        high=sum(ABUNDANCE[e.A]*quad(lambda t:float(e.differential(k,np.array(t))),200.,e.endpoint(k))[0]
                 for e in es if e.endpoint(k)>200)
        audit[key]=dict(incident_MeV=k,elastic_barn=sigma,response_range_barn=float(sum(w)),
            high_recoil_above200_probability=high/sigma,quadrature_relative_error=err,
            independent_integral_relative_error=err2,
            exact_vs_NR_max_endpoint_fraction=max(e.endpoint(k)/e.endpoint(k,False)-1 for e in es))
        weights[key]=w;print(json.dumps(dict(stage='neutron_recoil',key=key,**audit[key])),flush=True)
    # Same detector law and gains for all hypotheses. Values are conditional
    # selected shapes, with no source-rate measurement smuggled into the prior.
    for key,w in weights.items():
        grid=[];use=w>0;lw=np.log(w[use])
        for i in range(7):
            row=[]
            for j in range(7):
                kernel=np.load(KERNEL/f'node_{i}_{j}.npy',mmap_mode='r')[use]
                v=logsumexp(kernel+lw[:,None,None],axis=0);row.append(v-logsumexp(v))
            grid.append(row)
        t=LogTensor(grid,2);np.savez_compressed(out/f'{key}.npz',coefficients=t.coefficients,weights=w)
    write(out/'manifest.json',dict(version=VERSION,neutron_version=N_VERSION,source_hash=source_fingerprint(ROOT),
        evaluator_version=EVALUATOR_VERSION,raw_manifest_sha256=sha(DATA/'neutron_data_manifest.json'),
        kernel_manifest_sha256=sha(KERNEL/'manifest.json'),inputs={r['file']:r['sha256'] for r in raw['rows']},
        outputs={p.name:sha(p) for p in out.glob('*.npz')},audit=audit,angular_audit=angular,
        source_prior='free nonnegative weights on nine declared incident kinetic energies, not a measured source flux',
        coverage='0.5--20 MeV elastic scattering only; no claim of all continuous incident spectra',
        inference_tier='approximate_recast',old_artifacts_revalidated_sha256=sha(OLD)))


SCENARIOS={
 'reference':dict(legacy_neutron=True),
 'neutron_tagged':{},
 'neutron_untagged_stress':dict(no_tag=True),
 'neutron_multiscatter_alternative':dict(ms=True),
 'joint_SM':dict(atmo_free=True,split=True),
 'joint_SM_EC08':dict(atmo_free=True,split=True,high=.8),
 'joint_SM_EC10':dict(atmo_free=True,split=True,high=1.),
 'joint_SM_MSSI2':dict(atmo_free=True,split=True,transfer=2.),
 'joint_SM_control_contamination':dict(atmo_free=True,split=True,contamination=True),
}

class Run:
    def __init__(self,out,bankpath,*,read=False):
        self.out=Path(out)
        if not read:self.out.mkdir(parents=True,exist_ok=False)
        self.bankpath=bankpath;self.manifest=json.loads((bankpath/'manifest.json').read_text())
        self.source=source_fingerprint(ROOT);self.files=preserved()
        if self.manifest['source_hash']!=self.source:raise ValueError('Stale neutron bank; revalidate explicitly')
        self.nt={}
        for name,h in self.manifest['outputs'].items():
            if sha(bankpath/name)!=h:raise ValueError('Changed neutron bank')
            with np.load(bankpath/name) as z:self.nt[Path(name).stem]=LogTensor.from_coefficients(z['coefficients'],2)
        self.am=json.loads((ATMO/'manifest.json').read_text());self.at={}
        for name,h in self.am['outputs'].items():
            if sha(ATMO/name)!=h:raise ValueError('Changed atmospheric bank')
            with np.load(ATMO/name) as z:self.at[Path(name).stem]=LogTensor.from_coefficients(z['coefficients'],2)
        self.bank,self.inputs,self.cfg,self.spec,_=latest_bank(ROOT);self.candidates={}
        for folder,label in LABELS.items():
            p=ARCHIVE/folder
            with np.load(p/'signal.npz') as z:t=LogTensor.from_coefficients(z['coefficients'],2)
            self.candidates[label]=dict(tensor=t,path=p,result=json.loads((p/'result.json').read_text()))
        b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline');x,y=b['x_edges'],b['y_edges']
        xc,yc=(x[1:]+x[:-1])/2,(y[1:]+y[:-1])/2
        self.window=((xc[:,None]>=450)&(yc[None,:]<=4)).ravel()
        self.cell=(np.searchsorted(x,540.07916)-1)*(len(y)-1)+np.searchsorted(y,3.966964)-1
        self.event_hash=digest([s.model_dump(mode='json') for s in self.spec.samples])
        self.warm=json.loads((ROOT/'benchmarks/explanation_agent_v2_20261015/shared/null_reference/fit.json').read_text())['evaluation']['parameters']
        self.attempts=[];self.rows=[];self.endpoints={}
        if not read:
            write(self.out/'contract.json',dict(version=VERSION,evaluator_version=EVALUATOR_VERSION,
                source_hash=self.source,event_hash=self.event_hash,neutron_manifest_sha256=sha(bankpath/'manifest.json'),
                atmo_manifest_sha256=sha(ATMO/'manifest.json'),preservation_sha256=sha(OLD),
                observation_counts={s.name:int(sum(s.counts)) for s in self.spec.samples},
                scenarios=SCENARIOS,labels=LABELS,max_profile_starts=90,
                local_pvalue=None,global_pvalue=None,inference_tier='approximate_recast',official_reproduction=False,
                atmospheric_caveat='published DUNE table site label unresolved (Fermilab vs SURF), not certified LZ flux',
                detector_caveat='shared conditional moment response, official rare tails/energy-dependent selection missing'))

    def engine(self,scenario,label='A14'):
        setting=SCENARIOS[scenario];bank=dict(self.bank);candidate=self.candidates[label]
        if 'high' in setting:
            bank['lines']={}
            for iso,lines in self.bank['lines'].items():
                bank['lines'][iso]=[]
                for item in lines:
                    p=ROOT/f"benchmarks/lz_ec_measured_bank_v3_20261012/{iso}_{item['mode']}_{setting['high']}.npz"
                    with np.load(p) as z:t=LogTensor.from_coefficients(z['coefficients'],3 if item['shell'] else 2)
                    bank['lines'][iso].append(dict(item,tensor=t))
        bank['ordinary']=LogTensor.from_coefficients(np.concatenate([bank['ordinary'].coefficients,
            candidate['tensor'].coefficients[:,:,None]],axis=2),2)
        bank['ordinary_keys']=list(bank['ordinary_keys'])+[KEY]
        bank['hash']=digest(dict(parent=bank['hash'],setting=setting,signal=sha(candidate['path']/'signal.npz'),
            neutron=sha(self.bankpath/'manifest.json'),atmo=sha(ATMO/'manifest.json')))
        d=self.spec.model_dump(mode='json');free=setting.get('atmo_free',False)
        if free:_drop_aux(d,{'atmospheric_NR'})
        if setting.get('no_tag') or setting.get('ms'):_drop_aux(d,{'lambda_PN','lambda_DN'})
        for c in d['components']:
            if c['name'] in ('MSSI_wall','MSSI_rfr'):
                for s in ('science','prompt','delayed'):
                    c['expected_counts'][s]=(np.array(c['expected_counts'][s])*setting.get('transfer',1.)).tolist()
        if setting.get('contamination'):
            for i in range(12):
                name=f'control_other_{i}';_parameter(d,name,.1,30.);v=np.zeros(12);v[i]=1
                _component(d,name,name,{'MSSI_disjoint':v})
        keys=[f'band_{i}' for i in range(4)] if free else ['dune_with']
        args=dict(source_constraint=True,split_survival=setting.get('split',False),
            atmospheric_tensors=[self.at[k] for k in keys],
            raw_science_yields=[self.am['audit'][k]['raw_selected_count'] for k in keys] if free else [.11],free_bands=free)
        spec=ExperimentSpec.model_validate(d)
        if setting.get('legacy_neutron'):e=AtmosphericLikelihood(spec,bank,self.inputs,self.cfg,KEY,**args)
        else:e=SMAlternativesLikelihood(spec,bank,self.inputs,self.cfg,KEY,**args,
            neutron_tensors=list(self.nt.values()),neutron_labels=list(self.nt),
            neutron_science_constraint=(.02,.02) if setting.get('ms') else None)
        e.audit_fixed={}
        if setting.get('no_tag'):e.audit_fixed={'lambda_PN':0.,'lambda_DN':0.}
        if setting.get('ms'):e.audit_fixed={'lambda_PN':.05,'lambda_DN':.87}
        e.upper[e.index['signal_strength']]=min(e.upper[e.index['signal_strength']],candidate['result']['signal_upper_from_unitarity'])
        e.likelihood_hash=digest(dict(parent=e.likelihood_hash,source=self.source,upper=e.upper.tolist(),
                                     fixed=e.audit_fixed,event_hash=self.event_hash))
        return e

    def fit(self,e,key,dm,warm=None,extra_fixed=None):
        directory=self.out/key;directory.mkdir(parents=True,exist_ok=False)
        start=dict(zip(e.names,map(float,e.initial)));start.update({k:v for k,v in (warm or self.warm).items() if k in start})
        fixed=dict(e.audit_fixed);fixed.update(extra_fixed or {})
        if not dm:fixed['signal_strength']=0.
        else:start['signal_strength']=max(.8,start['signal_strength'])
        start.update(fixed)
        for attempt in range(4):
            if len(self.attempts)>=90:raise RuntimeError('Declared profile-start budget exhausted')
            print(json.dumps(dict(stage='fit',key=key,attempt=attempt+1)),flush=True);t=time.monotonic()
            r=e.profile(fixed,warm=start,tolerance=5e-5,max_evaluations=5000,max_iterations=900)
            write(directory/f'attempt_{attempt+1}.json',r)
            self.attempts.append(dict(key=key,attempt=attempt+1,seconds=time.monotonic()-t,converged=r['converged'],
                                     kkt=r['kkt'],optimizer_evaluations=r['optimizer_evaluations']))
            write(self.out/'attempts.json',self.attempts);start=r['evaluation']['parameters']
            if r['converged']:write(directory/'fit.json',r);return r
            if attempt==2:
                start={n:.999*start[n]+.001*float(e.initial[i]) for i,n in enumerate(e.names)};start.update(fixed)
        raise ArithmeticError('Unresolved optimizer; not physical exclusion: '+key)

    def diagnostics(self,e,r):
        pars=r['evaluation']['parameters'];x=np.array([pars[n] for n in e.names]);mu,jac,comp=e.prediction(x)
        terms=mu-xlogy(e.counts,mu)+gammaln(e.counts+1);aux=e._compute(x)[3]
        err=float(sum(terms)+aux-r['evaluation']['nll'])
        if abs(err)>1e-8:raise ArithmeticError('Independent Poisson NLL disagreement')
        parts={'auxiliary':aux}
        for name,sl in e.base.slices.items():
            if name=='science':
                parts['science_window']=float(terms[sl][self.window].sum());parts['science_other']=float(terms[sl][~self.window].sum())
            else:parts[name]=float(terms[sl].sum())
        sl=e.base.slices['science'];counts={}
        groups={'neutron':lambda n:n.startswith('neutron'), 'atmospheric':lambda n:n.startswith('atmospheric'),
                'EC':lambda n:n in ('Xe124','I125'),'ER':lambda n:n.startswith('er_'),
                'MSSI':lambda n:n.startswith('MSSI'),'AC':lambda n:n=='accidentals','signal':lambda n:n=='signal'}
        for group,predicate in groups.items():
            v=sum((v for n,v in comp.items() if predicate(n)),np.zeros_like(mu))
            counts[group]=dict(science=float(v[sl].sum()),window=float(v[sl][self.window].sum()),event_bin=float(v[sl][self.cell]),
                prompt=float(v[e.base.slices['prompt']].sum()),delayed=float(v[e.base.slices['delayed']].sum()))
        return dict(parts=parts,counts=counts,nll_check_error=err,parameters=pars,
                    event_bin_total=float(mu[sl][self.cell]),known_window_is_post_selection=True)

    def pair(self,scenario,label='A14',null=None):
        e=self.engine(scenario,label)
        if null is None:null=self.fit(e,f'{scenario}/null',False)
        alt=self.fit(e,f'{scenario}/{label}',True,null['evaluation']['parameters'])
        dn,da=self.diagnostics(e,null),self.diagnostics(e,alt);q=2*(null['evaluation']['nll']-alt['evaluation']['nll'])
        if q < -1e-6:raise ArithmeticError('Nested alternative worse than null')
        row=dict(scenario=scenario,candidate=label,null_nll=null['evaluation']['nll'],dm_nll=alt['evaluation']['nll'],q=q,
            dm_selected_count=da['counts']['signal']['science'],neutron_null_science=dn['counts']['neutron']['science'],
            neutron_null_window=dn['counts']['neutron']['window'],neutron_null_delayed=dn['counts']['neutron']['delayed'],
            neutron_dm_science=da['counts']['neutron']['science'],atmospheric_null_science=dn['counts']['atmospheric']['science'],
            window_q=2*(dn['parts']['science_window']-da['parts']['science_window']),
            other_science_q=2*(dn['parts']['science_other']-da['parts']['science_other']),
            auxiliary_q=2*(dn['parts']['auxiliary']-da['parts']['auxiliary']),kkt_null=null['kkt'],kkt_dm=alt['kkt'])
        self.rows.append(row);self.endpoints[(scenario,label)]=(e,null,alt)
        write(self.out/scenario/f'{label}_diagnostics.json',dict(null=dn,dm=da))
        with (self.out/'comparison.csv').open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerows(self.rows)
        print(json.dumps(dict(stage='comparison',**row)),flush=True);return null

    def run(self):
        for scenario in SCENARIOS:
            null=self.pair(scenario)
            if scenario in ('neutron_tagged','joint_SM'):
                for label in ('AA','A14_A2','A14_A8'):self.pair(scenario,label,null)
        checks=[]
        for scenario in ('neutron_tagged','neutron_untagged_stress','joint_SM'):
            e,n,a=self.endpoints[(scenario,'A14')]
            for dm,ref in ((False,n),(True,a)):
                warm=dict(ref['evaluation']['parameters'])
                for name in e.neutron_names:warm[name]=.7
                for name in e.names:
                    if name.startswith('atmo_band_'):warm[name]=.4
                r=self.fit(e,f'restarts/{scenario}_{dm}',dm,warm)
                err=abs(r['evaluation']['nll']-ref['evaluation']['nll'])
                checks.append(dict(scenario=scenario,dm=dm,nll_difference=err,passed=err<1e-3))
        write(self.out/'restart_checks.json',checks)
        if not all(c['passed'] for c in checks):raise ArithmeticError('Restart mismatch; preserve and investigate')
        preserved()
        write(self.out/'summary.json',dict(status='fits_completed',profiles=len(self.attempts),pairs=len(self.rows),
            source_hash=self.source,evaluator_version=EVALUATOR_VERSION,event_hash=self.event_hash,
            inference_tier='approximate_recast',global_pvalue=None,local_pvalue=None,
            objective_calls=sum(a['optimizer_evaluations'] for a in self.attempts),real_api_calls=0,toys=0))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bank',type=Path,default=ROOT/'benchmarks/sm_neutron_bank_v1_20261015');a=p.parse_args()
    if a.prepare:prepare(a.output)
    else:Run(a.output,a.bank).run()
