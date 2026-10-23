"""Latest measured-EC likelihood adapter for general scored F-vectors.

Background/data are locked to 2026-10-12 activity_selection. Only the signal is
new. It shares the same gain nuisance with NR/ER/EC; no broad-tail invention.
"""
from pathlib import Path
import json,hashlib
import numpy as np
from scipy.special import logsumexp
from .schemas import digest
from .search import source_fingerprint
from . import EVALUATOR_VERSION
from .amplitude_lz_evaluator import load_prepared
from .lz_ec_measured import LogTensor,MeasuredLikelihood
from .lz_2d_approx import MomentResponse,anchor_efficiency
from .lz_ec_background import _drop_aux
from .experiment_likelihood import ExperimentSpec
from .f_matching import compile_nr,matching_audit
from .f_grammar import candidate_audit
from .f_nuclear import recoil_rate,SpinBank,sha,write

VERSION='f-lz-measured-1.2.0'
BANK='benchmarks/lz_ec_measured_bank_v3_20261012'
BASE='r1_constant_delta300'
KEY='f_candidate'


def latest_bank(root):
    root=Path(root);bank=root/BANK;contract=json.loads((bank/'contract.json').read_text())
    for path,h in contract['files'].items():
        if sha(root/path)!=h:raise ValueError('Changed measured background input/kernel: '+path)
    with np.load(bank/'ordinary.npz') as z:ordinary=LogTensor.from_coefficients(z['coefficients'],2)
    inp=json.loads((root/'data/lz_ec_rare_sources_20261012/extracted_inputs.json').read_text())
    cfg=json.loads((root/'configs/lz_ec_measured_inputs_20261012.json').read_text())
    lines={};files=[bank/'ordinary.npz']
    for iso in ('Xe124','I125'):
        ls=list(inp['ec_lines'][iso])
        if iso=='I125':ls+=[dict(mode='higher_low')]
        lines[iso]=[]
        for line in ls:
            shell=('M' if line['mode']=='MM' else 'L') if iso=='Xe124' and line['mode'] in ('LL','LM','LN','MM') else None
            path=bank/f'{iso}_{line["mode"]}_0.9.npz';files.append(path)
            with np.load(path) as z:t=LogTensor.from_coefficients(z['coefficients'],3 if shell else 2)
            lines[iso].append(dict(tensor=t,shell=shell,mode=line['mode']))
    bank=dict(ordinary=ordinary,ordinary_keys=contract['keys'],lines=lines,hash=digest({p.name:sha(p) for p in files}))
    spec=ExperimentSpec.model_validate_json((root/f'benchmarks/lz_ec_rare_20261012/EC_q0p9/{BASE}/spec.json').read_text())
    d=spec.model_dump(mode='json');_drop_aux(d,{'Xe124'});spec=ExperimentSpec.model_validate(d)
    return bank,inp,cfg,spec,contract


def kernel_contract(root):
    paths=['src/dm_discovery/lz_2d_approx.py','benchmarks/lz_2d_response_v1_20261010/moments.csv',
        'benchmarks/amplitude_campaign_20261011/moment_baseline.npz']
    return dict(files={p:sha(root/p) for p in paths},nodes=7,radius=4.,quadrature=24,
                representation='conditional NR log-bin kernel times fixed inherited energy acceptance')


def prepare_signal_kernels(root,out):
    root=Path(root);out=Path(out);c=kernel_contract(root)
    if out.exists():
        if json.loads((out/'contract.json').read_text())!=c:raise ValueError('Signal kernel contract changed')
    else:out.mkdir(parents=True);write(out/'contract.json',c)
    base=load_prepared(root/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    r=MomentResponse(root/'benchmarks/lz_2d_response_v1_20261010');energy=base['nr_energy'];nodes=4*np.cos(np.pi*np.arange(7)/6)
    for i,a in enumerate(nodes):
        for j,b in enumerate(nodes):
            path=out/f'node_{i}_{j}.npy'
            if path.exists():continue
            print(json.dumps(dict(stage='shared_NR_gain_kernel',i=i,j=j)),flush=True)
            v=r.kernel('NR',energy,base['x_edges'],base['y_edges'],g1=.110+.002*a,g2=34.5+1.1*b,order=24,logarithmic=True)
            v=v-logsumexp(v,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(energy))[:,None,None]
            np.save(path,v)
    write(out/'manifest.json',dict(contract=c,hashes={p.name:sha(p) for p in sorted(out.glob('node_*.npy'))}))


def signal_bank(root,kernel_path,card,spinbank):
    root=Path(root);kernel_path=Path(kernel_path);manifest=json.loads((kernel_path/'manifest.json').read_text())
    if manifest['contract']!=kernel_contract(root):raise ValueError('Changed signal kernel')
    base=load_prepared(root/'benchmarks/amplitude_campaign_20261011','moment_baseline');energy=base['nr_energy']
    from .f_energy import integrated_weights
    center=kernel_path/'node_3_3.npy'
    if sha(center)!=manifest['hashes'][center.name]:raise ValueError('Signal kernel hash mismatch')
    acceptance=np.exp(logsumexp(np.load(center,mmap_mode='r'),axis=(1,2)))
    agg,audit,spectrum=integrated_weights(card,spinbank,energy,acceptance)
    if not np.any(agg>0):raise NotImplementedError('No nonzero leading signal; cancellations/closed support are not physical exclusions')
    with np.errstate(divide='ignore'):lw=np.log(agg)
    rows=[];counts=[]
    for i in range(7):
        rr=[];cc=[]
        for j in range(7):
            path=kernel_path/f'node_{i}_{j}.npy'
            if sha(path)!=manifest['hashes'][path.name]:raise ValueError('Signal kernel hash mismatch')
            v=np.load(path,mmap_mode='r');signal=logsumexp(v+lw[:,None,None],axis=0);total=logsumexp(signal)
            rr.append(signal-total);cc.append(float(np.exp(total)*220*4710))
        rows.append(rr);counts.append(cc)
    tensor=LogTensor(rows,2);counts=np.array(counts);count=float(counts[3,3])
    if np.max(abs(counts/count-1))>1e-10:raise ArithmeticError('Fixed acceptance should give gain-independent selected normalization')
    audit.update(reference_selected_count=count,signal_kernel_hash=digest(manifest),energy_window_keV=[1,700],
                 outside_energy_window='unscored; signal model restricted to declared detector analysis window')
    return tensor,audit,spectrum


class LatestFEvaluator:
    def __init__(self,root,kernels,spinbank):
        self.root=Path(root);self.kernels=Path(kernels);self.spinbank=SpinBank(spinbank)
        self.bank,self.inputs,self.config,self.spec,raw=latest_bank(root)
        self.contract=dict(version=VERSION,background='activity_selection',background_inputs=raw['files'],background_bank_hash=self.bank['hash'],
            signal_kernel=digest(json.loads((self.kernels/'manifest.json').read_text())),nuclear_bank=self.spinbank.hash,
            dataset_hash=MeasuredLikelihood(self.spec,self.bank,self.inputs,self.config,BASE).dataset_hash,inference_tier='approximate_recast',
            local_pvalue=None,global_pvalue=None,official_reproduction=False)
        self.null=None
    def make(self,tensor=None):
        bank=dict(self.bank);candidate=BASE
        if tensor is not None:
            coeff=np.concatenate([self.bank['ordinary'].coefficients,tensor.coefficients[:,:,None]],axis=2)
            bank['ordinary']=LogTensor.from_coefficients(coeff,2);bank['ordinary_keys']=list(self.bank['ordinary_keys'])+[KEY]
            bank['hash']=digest(dict(old=self.bank['hash'],signal_coefficients=tensor.coefficients.tolist()));candidate=KEY
        return MeasuredLikelihood(self.spec,bank,self.inputs,self.config,candidate,source_constraint=True)
    def validated_null(self,profile,out):
        if self.null is not None:
            if not self.null['converged']:raise ArithmeticError('Invalid cached null; no reward is allowed')
            return self.null
        e=self.make();attempts=[];warm=None
        historical=self.root/'benchmarks/lz_ec_measured_final_v2_20261012/activity_selection/null.json'
        for number in range(3):
            if number==1 and historical.exists():
                # Starting coordinates only: reevaluate/reoptimize under current
                # hashes; no historical NLL or convergence status is imported.
                warm=json.loads(historical.read_text())['evaluation']['parameters']
            r=profile(e,{'signal_strength':0.},warm);attempts.append(r)
            write(out/'null_attempts.json',attempts)
            if r['converged']:
                self.null=r;write(out/'null.json',r);return r
            warm=r['evaluation']['parameters']
        # Never leave a failed fit in a shared cache.
        raise ArithmeticError('Measured null fit unresolved after three recorded starts')

    def evaluate(self,card,out,penalty=.15,*,ledger=None):
        out=Path(out);out.mkdir(parents=True,exist_ok=False);write(out/'candidate.json',card.model_dump(mode='json'))
        from .incoming_population import population_audit
        population=population_audit(card);write(out/'population.json',population)
        if population['status'] in ('below_float_range','exact_zero_population'):
            return dict(status='population_unavailable',reward=None,reason='No representable incoming population under declared assumptions',population=population,**self.contract)
        fixed_particle=population['fixed_particle_normalization']
        theory=candidate_audit(card);write(out/'theory.json',theory)
        if theory['status']=='numerical_unresolved':return dict(status=theory['status'],reward=None,reason='Finite-domain amplitude check did not pass')
        # Preserve a calculable free-amplitude jet even if the nuclear evaluator
        # lacks the intrinsic-momentum matrix elements needed for its data score.
        if not card.exchanges and card.species=='Dirac':
            from .f_velocity_jet import jet_audit
            write(out/'free_velocity_jet.json',jet_audit(card))
        coefficients,reports=compile_nr(card);nr=matching_audit(card,coefficients);write(out/'matching.json',nr)
        signal,forward,spectrum=signal_bank(self.root,self.kernels,card,self.spinbank)
        write(out/'forward.json',forward);write(out/'spectrum.json',spectrum)
        np.savez_compressed(out/'signal.npz',coefficients=signal.coefficients)
        def profile(e,fixed=None,warm=None):
            if ledger is None:return e.profile(fixed,warm=warm)
            job=ledger.perform('profile',dict(likelihood=e.likelihood_hash,fixed=fixed,warm=warm),lambda:e.profile(fixed,warm=warm),units=5000)
            if job['status']!='returned':raise ArithmeticError('Profile execution failed: '+job.get('reason','unknown'))
            return job['value']
        self.validated_null(profile,out)
        e=self.make(signal);attempts=[];warm=self.null['evaluation']['parameters']
        largest=max(r['max_abs_eigenvalue'] for n in theory['partial_waves'].values() for r in n['points'])
        if fixed_particle and largest>.5:
            return dict(status='physical_rejection',reward=None,reason='Fixed particle amplitude violates tested partial-wave bound')
        # Constrain the fit itself; do not discard a structure merely because
        # its unconstrained best normalization would violate unitarity.
        bound=(.5/largest)**2*forward['reference_selected_count'] if largest>0 else float(e.upper[e.index['signal_strength']])
        if fixed_particle:e.upper[e.index['signal_strength']]=max(e.upper[e.index['signal_strength']],forward['reference_selected_count']*1.01)
        e.upper[e.index['signal_strength']]=min(e.upper[e.index['signal_strength']],bound)
        e.likelihood_hash=digest(dict(original=e.likelihood_hash,signal_upper=float(e.upper[e.index['signal_strength']]),unitarity='finite_domain'))
        for start in (None,1.,3.):
            w=dict(warm)
            if start is not None:w['signal_strength']=min(start,float(e.upper[e.index['signal_strength']])/2)
            best=profile(e,{'signal_strength':forward['reference_selected_count']} if fixed_particle else None,warm=w);attempts.append(best)
            if best['converged']:break
        write(out/'fits.json',attempts)
        if not best['converged']:raise ArithmeticError('Measured alternative fit unresolved')
        difference=self.null['evaluation']['nll']-best['evaluation']['nll']
        if difference < -1e-6 and not fixed_particle:raise ArithmeticError('Alternative worse than nested null')
        mu=best['evaluation']['parameters']['signal_strength'];scale=np.sqrt(mu/forward['reference_selected_count'])
        # Partial waves scale linearly with a common amplitude normalization.
        largest=max(r['max_abs_eigenvalue'] for n in theory['partial_waves'].values() for r in n['points'])
        if largest*scale>.5:return dict(status='physical_rejection',reward=None,reason='Fitted normalization violates tested partial-wave bound',fitted_eigenvalue=largest*scale)
        complexity=card.complexity();improvement=2*(difference if fixed_particle else max(0.,difference));cost=penalty*complexity['score']
        result=dict(status='scored',reward=improvement-cost,likelihood_improvement=improvement,complexity=complexity,penalty_weight=penalty,complexity_penalty=cost,
            population=population,normalization='fixed_particle' if fixed_particle else 'profiled_amplitude',
            fitted_signal_count=mu,amplitude_scale=float(scale),fitted_coefficient_GeV_minus2=float(scale*card.coefficient_GeV_minus2) if card.blocks else None,
            fitted_max_partial_wave=float(largest*scale),signal_upper_from_unitarity=float(bound),best_nll=best['evaluation']['nll'],null_nll=self.null['evaluation']['nll'],
            active_chart_directions=theory['active_chart_directions'],nr_operators=forward['operators'],
            reference_selected_count=forward['reference_selected_count'],matching_max_error=nr.get('maximum_relative_error'),
            optimizer_profiles=len(attempts),optimizer_evaluations=sum(r['optimizer_evaluations'] for r in attempts),
            source_hash=source_fingerprint(self.root),evaluator_version=EVALUATOR_VERSION,**self.contract)
        write(out/'result.json',result);return result
