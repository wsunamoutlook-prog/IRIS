"""Finite, paired SM atmospheric-neutrino/DM audit. No theory search."""
from pathlib import Path
import argparse, csv, hashlib, json, time
import numpy as np
from scipy.special import logsumexp, xlogy, gammaln
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.atmospheric_neutrino import Flux, load_dune, recoil_rate, integrated_weights
from dm_discovery.atmospheric_likelihood import AtmosphericLikelihood
from dm_discovery.lz_ec_measured import LogTensor, MeasuredLikelihood, normalized
from dm_discovery.f_lz_latest import latest_bank, KEY, kernel_contract
from dm_discovery.lz_ec_background import _drop_aux
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.f_nuclear import sha
from dm_discovery.lz_2d_approx import anchor_efficiency

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/atmospheric_neutrino_20261015'
KERNEL=ROOT/'benchmarks/f_signal_kernels_20261013'
ARCHIVE=ROOT/'benchmarks/f_de_metadata_verified_20261013'
LABELS={'candidate_01':'A14','candidate_02':'AA','candidate_03':'A14_A2','candidate_04':'A14_A8'}
VERSION='atmospheric-comparison-1.0.0'

def write(path,value):
    def encode(v):
        if isinstance(v,np.ndarray):return v.tolist()
        if isinstance(v,np.generic):return v.item()
        raise TypeError(type(v).__name__)
    Path(path).write_text(json.dumps(value,indent=2,allow_nan=False,default=encode)+'\n')

def flux_slice(f,lo,hi):
    e=np.r_[lo,f.energy_GeV[(f.energy_GeV>lo)&(f.energy_GeV<hi)],hi]
    return Flux(e,f.value(e),f'{f.label}_{lo}_{hi}')

def prepare(out):
    out.mkdir(parents=True,exist_ok=False)
    base=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    energy=base['nr_energy'];manifest=json.loads((KERNEL/'manifest.json').read_text())
    if manifest['contract']!=kernel_contract(ROOT):raise ValueError('Changed kernel law')
    for name,h in manifest['hashes'].items():
        if sha(KERNEL/name)!=h:raise ValueError('Changed NR kernel')
    f=load_dune(DATA/'dune_with_muon_solmin.d')
    spectra={'dune_with':f,'dune_without':load_dune(DATA/'dune_without_muon_solmin.d')}
    bounds=[.01,.1,.3,1.,1e4]
    spectra.update({f'band_{i}':flux_slice(f,a,b) for i,(a,b) in enumerate(zip(bounds[:-1],bounds[1:]))})
    rows={};audit={};weights={};times={}
    for key,flux in spectra.items():
        start=time.monotonic();w=integrated_weights(flux,energy,order=8);w2=integrated_weights(flux,energy,order=4)
        eff=anchor_efficiency(energy);err=sum(abs(w-w2)*eff)/sum(w*eff)
        if err>1e-3:raise ArithmeticError('Energy integration not converged')
        weights[key]=w
        audit[key]=dict(raw_selected_count=float(w@eff*4710*220),energy_quadrature_relative_L1=float(err),
            flux_domain_GeV=[float(flux.energy_GeV[0]),float(flux.energy_GeV[-1])],
            selected_under_2keV_fraction=float(sum(w[energy<2]*eff[energy<2])/sum(w*eff)))
        times[key]=time.monotonic()-start
        print(json.dumps(dict(stage='integrated_recoil',key=key,**audit[key])),flush=True)
    if not np.allclose(sum(weights[f'band_{i}'] for i in range(4)),weights['dune_with'],rtol=1e-8,atol=1e-30):
        raise ArithmeticError('Flux-band sum does not recover full physical flux')
    for key,w in weights.items():
        grid=[]
        with np.errstate(divide='ignore'):lw=np.log(w)
        for i in range(7):
            rr=[]
            for j in range(7):
                k=np.load(KERNEL/f'node_{i}_{j}.npy',mmap_mode='r')
                v=logsumexp(k+lw[:,None,None],axis=0);rr.append(v-logsumexp(v))
            grid.append(rr)
        t=LogTensor(grid,2)
        np.savez_compressed(out/f'{key}.npz',coefficients=t.coefficients,weights=w)
        print(json.dumps(dict(stage='folded',key=key)),flush=True)
    e=np.arange(1.,701.)
    np.savetxt(out/'recoil_spectra.csv',np.c_[e,*[recoil_rate(flux,e) for flux in spectra.values()]],delimiter=',',
        header='energy_keV,'+','.join(spectra),comments='')
    # Actual source-energy contributions, before detector folding; no arbitrary E^-2.
    high=recoil_rate(f,np.array([10.,100.,248.]),max_energy=10.)
    total=recoil_rate(f,np.array([10.,100.,248.]))
    audit['over_10GeV_recoil_fraction']=(1-high/total).tolist()
    inputs={str(p.relative_to(ROOT)):sha(p) for p in DATA.iterdir() if p.is_file()}
    outputs={p.name:sha(p) for p in out.glob('*.npz')}
    write(out/'manifest.json',dict(version=VERSION,evaluator_version=EVALUATOR_VERSION,
        source_hash=source_fingerprint(ROOT),inputs=inputs,kernel_manifest_hash=sha(KERNEL/'manifest.json'),
        audit=audit,outputs=outputs,seconds=times,band_edges_GeV=bounds,
        scope='SM vector-charge elastic ground state + Helm; no axial/inelastic/transport certificate',
        missing='run-weighted solar modulation, correlated flux/nuclear errors, official selected response',
        inference_tier='approximate_recast'))

class Run:
    def __init__(self,out,bankpath):
        self.out=out;out.mkdir(parents=True,exist_ok=False)
        self.bank,self.inputs,self.cfg,self.spec,_=latest_bank(ROOT)
        self.source=source_fingerprint(ROOT);self.attempts=[];self.rows=[];self.endpoints={}
        self.bankpath=bankpath;self.manifest=json.loads((bankpath/'manifest.json').read_text())
        if self.manifest['source_hash']!=self.source:raise ValueError('Stale atmospheric bank; rebuild or explicitly revalidate')
        for p,h in self.manifest['inputs'].items():
            if sha(ROOT/p)!=h:raise ValueError('Changed source data')
        self.tensors={}
        for name,h in self.manifest['outputs'].items():
            if sha(bankpath/name)!=h:raise ValueError('Changed atmospheric bank')
            with np.load(bankpath/name) as z:self.tensors[Path(name).stem]=LogTensor.from_coefficients(z['coefficients'],2)
        preservation=json.loads((ROOT/'logs/atmospheric_before_20261015/preservation.json').read_text())
        # New modules and version do not change old theory/detector formulas.
        for p,h in preservation.items():
            if p.startswith('src/') and p!='src/dm_discovery/__init__.py' and sha(ROOT/p)!=h:
                raise ValueError('Old physics changed; signal must be regenerated: '+p)
        self.candidates={}
        for folder,label in LABELS.items():
            path=ARCHIVE/folder
            for p in path.iterdir():
                if p.is_file() and sha(p)!=preservation[str(p.relative_to(ROOT))]:raise ValueError('Changed historical candidate')
            with np.load(path/'signal.npz') as z:t=LogTensor.from_coefficients(z['coefficients'],2)
            self.candidates[label]=dict(tensor=t,path=path,result=json.loads((path/'result.json').read_text()))
        prep=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
        x,y=prep['x_edges'],prep['y_edges'];xc,yc=(x[1:]+x[:-1])/2,(y[1:]+y[:-1])/2
        self.window=((xc[:,None]>=450)&(yc[None,:]<=4)).ravel()
        self.cell=(np.searchsorted(x,540.07916)-1)*(len(y)-1)+np.searchsorted(y,3.966964)-1
        self.event_hash=digest([s.model_dump(mode='json') for s in self.spec.samples])
        write(out/'contract.json',dict(version=VERSION,source_hash=self.source,evaluator_version=EVALUATOR_VERSION,
            dataset_hash=MeasuredLikelihood(self.spec,self.bank,self.inputs,self.cfg,'r1_constant_delta300').dataset_hash,
            event_hash=self.event_hash,neutrino_manifest_sha256=sha(bankpath/'manifest.json'),
            old_signal_provenance='unchanged full signal artifacts; existing theory/detector sources checked against pre-change manifest',
            hypotheses='fixed historical DM shapes; no-DM vs same-background plus DM',
            global_pvalue=None,local_pvalue=None,official_reproduction=False,inference_tier='approximate_recast',
            observation_counts={s.name:int(sum(s.counts)) for s in self.spec.samples}))
        self.warm=json.loads((ROOT/'benchmarks/explanation_agent_v2_20261015/shared/null_reference/fit.json').read_text())['evaluation']['parameters']

    def engine(self,scenario,label='A14'):
        bank=dict(self.bank);candidate=self.candidates[label]
        bank['ordinary']=LogTensor.from_coefficients(np.concatenate([bank['ordinary'].coefficients,candidate['tensor'].coefficients[:,:,None]],axis=2),2)
        bank['ordinary_keys']=list(bank['ordinary_keys'])+[KEY]
        bank['hash']=digest(dict(parent=bank['hash'],signal=sha(candidate['path']/'signal.npz'),scenario=scenario,
            neutrino=sha(self.bankpath/'manifest.json')))
        d=self.spec.model_dump(mode='json')
        free=scenario in ('free_normalization','free_spectrum')
        if free:_drop_aux(d,{'atmospheric_NR'})
        if scenario=='raw_flux':
            i=d['auxiliary']['names'].index('atmospheric_NR');d['auxiliary']['covariance'][i][i]=.2**2
        for p in d['parameters']:
            if p['name']=='atmospheric_NR':p['upper']=1000.
        spec=ExperimentSpec.model_validate(d)
        if scenario=='legacy':e=MeasuredLikelihood(spec,bank,self.inputs,self.cfg,KEY,source_constraint=True)
        else:
            keys=[f'band_{i}' for i in range(4)] if scenario=='free_spectrum' else ['dune_without' if scenario=='without_muon' else 'dune_with']
            yields=[self.manifest['audit'][k]['raw_selected_count'] for k in keys]
            if scenario not in ('raw_flux','free_spectrum'):yields=[.11]
            e=AtmosphericLikelihood(spec,bank,self.inputs,self.cfg,KEY,source_constraint=True,
                atmospheric_tensors=[self.tensors[k] for k in keys],raw_science_yields=yields,
                free_bands=scenario=='free_spectrum')
        e.upper[e.index['signal_strength']]=min(e.upper[e.index['signal_strength']],candidate['result']['signal_upper_from_unitarity'])
        e.likelihood_hash=digest(dict(parent=e.likelihood_hash,source=self.source,version=VERSION,
            domain_upper=e.upper.tolist(),event_hash=self.event_hash))
        return e

    def fit(self,e,key,dm,warm=None):
        directory=self.out/key;directory.mkdir(parents=True,exist_ok=False)
        start=dict(zip(e.names,map(float,e.initial)));start.update({k:v for k,v in (warm or self.warm).items() if k in start})
        if dm:start['signal_strength']=max(.8,start['signal_strength'])
        fixed={} if dm else {'signal_strength':0.}
        for attempt in range(4):
            if len(self.attempts)>=80:raise RuntimeError('Declared 80-profile budget exhausted')
            print(json.dumps(dict(stage='fit',key=key,attempt=attempt+1)),flush=True);t=time.monotonic()
            r=e.profile(fixed,warm=start,tolerance=5e-5,max_evaluations=5000,max_iterations=900)
            write(directory/f'attempt_{attempt+1}.json',r)
            self.attempts.append(dict(key=key,attempt=attempt+1,seconds=time.monotonic()-t,
                converged=r['converged'],kkt=r['kkt'],optimizer_evaluations=r['optimizer_evaluations']))
            write(self.out/'attempts.json',self.attempts)
            start=r['evaluation']['parameters']
            if r['converged']:
                write(directory/'fit.json',r);return r
            if attempt in (1,2):start={n:.995*start[n]+.005*float(e.initial[i]) for i,n in enumerate(e.names)}
        raise ArithmeticError('Unresolved fit, not physical exclusion: '+key)

    def diagnostics(self,e,r):
        pars=r['evaluation']['parameters'];x=np.array([pars[n] for n in e.names]);mu,jac,comp=e.prediction(x)
        terms=mu-xlogy(e.counts,mu)+gammaln(e.counts+1)
        aux=e._compute(x)[3];independent=float(sum(terms)+aux)
        if abs(independent-r['evaluation']['nll'])>1e-8:raise ArithmeticError('NLL audit')
        parts={'auxiliary':aux};counts={}
        for name,sl in e.base.slices.items():
            if name=='science':
                parts['science_window']=float(terms[sl][self.window].sum());parts['science_other']=float(terms[sl][~self.window].sum())
            else:parts[name]=float(terms[sl].sum())
        sl=e.base.slices['science']
        for name,v in comp.items():
            if name.startswith('atmospheric') or name=='signal':counts[name]=dict(total=float(sum(v[sl])),window=float(sum(v[sl][self.window])),event_bin=float(v[sl][self.cell]))
        atmo=sum(v[sl] for n,v in comp.items() if n.startswith('atmospheric'))
        return dict(parts=parts,component_counts=counts,atmospheric_total=float(sum(atmo)),
            atmospheric_window=float(sum(atmo[self.window])),atmospheric_event_bin=float(atmo[self.cell]),
            atmospheric_nominal_ratio=float(sum(atmo)/.11),nll_check_error=independent-r['evaluation']['nll'],
            event_bin_total=float(mu[sl][self.cell]),parameters=pars,
            known_window_is_post_selection=True)

    def pair(self,scenario,label='A14',null=None):
        e=self.engine(scenario,label)
        if null is None:null=self.fit(e,f'{scenario}/null',False)
        alt=self.fit(e,f'{scenario}/{label}',True,null['evaluation']['parameters'])
        dn,da=self.diagnostics(e,null),self.diagnostics(e,alt)
        q=2*(null['evaluation']['nll']-alt['evaluation']['nll'])
        if q < -1e-6:raise ArithmeticError('Nested alternative worse than null')
        row=dict(scenario=scenario,candidate=label,null_nll=null['evaluation']['nll'],dm_nll=alt['evaluation']['nll'],q=q,
            dm_selected_count=alt['evaluation']['parameters']['signal_strength'],
            atmo_null_count=dn['atmospheric_total'],atmo_dm_count=da['atmospheric_total'],
            atmo_null_window=dn['atmospheric_window'],window_q=2*(dn['parts']['science_window']-da['parts']['science_window']),
            other_science_q=2*(dn['parts']['science_other']-da['parts']['science_other']),
            auxiliary_q=2*(dn['parts']['auxiliary']-da['parts']['auxiliary']),
            kkt_null=null['kkt'],kkt_dm=alt['kkt'])
        self.rows.append(row);self.endpoints[(scenario,label)]=(e,null,alt)
        write(self.out/scenario/f'{label}_diagnostics.json',dict(null=dn,dm=da))
        with (self.out/'comparison.csv').open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerows(self.rows)
        print(json.dumps(dict(stage='comparison',**row)),flush=True)
        return null

    def run(self):
        self.pair('legacy')
        for scenario in ('official_anchor','without_muon','raw_flux','free_normalization','free_spectrum'):
            null=self.pair(scenario)
            if scenario in ('official_anchor','free_spectrum'):
                for label in ('AA','A14_A2','A14_A8'):self.pair(scenario,label,null)
        checks=[]
        for scenario in ('official_anchor','free_normalization','free_spectrum'):
            e,n,a=self.endpoints[(scenario,'A14')]
            for isdm,ref in ((False,n),(True,a)):
                warm=dict(ref['evaluation']['parameters'])
                warm['atmospheric_NR']=10.
                if scenario=='free_spectrum':
                    for k in range(4):warm[f'atmo_band_{k}_count']=.4
                repeat=self.fit(e,f'restarts/{scenario}_{isdm}',isdm,warm)
                err=abs(repeat['evaluation']['nll']-ref['evaluation']['nll'])
                checks.append(dict(scenario=scenario,dm=isdm,restart_delta_nll=err,passed=err<1e-3))
            # Interior finite differences; avoid boundary-crossing artifacts.
            x=np.array([a['evaluation']['parameters'][n] for n in e.names]);f,g,*_=e._compute(x);errs=[]
            for j,name in enumerate(e.names):
                h=1e-5*max(1.,abs(x[j]));xp=x.copy();xm=x.copy();xp[j]+=h;xm[j]-=h
                if xm[j]<e.lower[j] or xp[j]>e.upper[j]:continue
                if np.any(e.offsets+e.F@xm<0) or np.any(e.offsets+e.F@xp<0):continue
                num=(e._compute(xp)[0]-e._compute(xm)[0])/(2*h)
                errs.append(abs(num-g[j])/max(1.,abs(num),abs(g[j])))
            checks.append(dict(scenario=scenario,gradient_scaled_error=max(errs),passed=max(errs)<2e-4))
        write(self.out/'checks.json',checks)
        write(self.out/'summary.json',dict(status='passed' if all(c['passed'] for c in checks) else 'unresolved',
            comparisons=len(self.rows),profile_starts=len(self.attempts),converged=sum(a['converged'] for a in self.attempts),
            objective_calls=sum(a['optimizer_evaluations'] for a in self.attempts),
            inference_tier='approximate_recast',official_reproduction=False,local_pvalue=None,global_pvalue=None,
            source_hash=self.source,evaluator_version=EVALUATOR_VERSION,event_hash=self.event_hash,
            mass_splitting_F='frozen historical candidates; only common amplitude strength refitted',
            missing='unprovided flux covariance/run-time modulation; axial/inelastic/secondary-neutron channels; official tail/response selection'))
        if not all(c['passed'] for c in checks):raise ArithmeticError('Numerical audit failed')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepare',type=Path);p.add_argument('--bank',type=Path,default=ROOT/'benchmarks/atmospheric_bank_20261015');p.add_argument('--output',type=Path)
    a=p.parse_args()
    if a.prepare:prepare(a.prepare)
    elif a.output:Run(a.output,a.bank).run()
    else:p.error('Specify --prepare or --output')
