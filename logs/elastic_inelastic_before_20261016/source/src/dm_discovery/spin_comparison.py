"""Shared frozen experiment and finite amplitude families for a spin comparison.

This module does not infer spin from one event. Search policy, reward, conditional
toy calibration and physics coverage are distinct artifacts of the runner.
"""
from pathlib import Path
import json
import numpy as np
from scipy.special import logsumexp
from .spin_zero import ScalarCandidate, ScalarBlock, scalar_recoil_rate
from .f_grammar import FCandidate,FBlock,Expression
from .f_matching import term
from .f_nuclear import recoil_rate,sha,SpinBank
from .f_energy import aggregate
from .external_o1 import nuclei
from .physics import C_KMS,KEV_GEV
from .f_lz_latest import latest_bank,kernel_contract,KEY
from .amplitude_lz_evaluator import load_prepared
from .lz_ec_measured import LogTensor
from .sm_alternatives import SMAlternativesLikelihood
from .lz_ec_background import _drop_aux
from .experiment_likelihood import ExperimentSpec
from .schemas import digest

VERSION='spin-comparison-1.0.0'
FAMILIES=('density','pseudoscalar','axial_current','mixed')
BASE_BOUNDS=((float(np.log10(500)),float(np.log10(5000))),(-100.,390.),(-1.3,2.),(-2.,2.))
PARAMETERS=('log10_mass_GeV','delta_keV','neutron_proton_ratio','slope')


def make_candidate(spin,family,x):
    if spin not in (0,.5) or family not in FAMILIES:raise ValueError('Undeclared spin/family')
    bounds=list(BASE_BOUNDS)+([(-2.,2.)] if family=='mixed' else [])
    if len(x)!=len(bounds) or not np.isfinite(x).all() or any(not a<=v<=b for v,(a,b) in zip(x,bounds)):
        raise ValueError('Outside declared search domain')
    const=lambda v:Expression(op='constant',value=float(v))
    dressing=Expression(op='add',args=(const(1),Expression(op='multiply',args=(const(x[3]),Expression(op='x')))))
    pairs=[(dressing,Expression(op='multiply',args=(const(x[2]),dressing)))]
    if family=='mixed':
        scale=.02 if spin==0 else 1e-4
        pairs.append((const(scale*x[4]),const(scale*x[4]*x[2])))
    common=dict(name=f'spin{spin}_{family}'.replace('.','p'),mass_GeV=float(10**x[0]),delta_keV=float(x[1]),reference_GeV=.25,coefficient_GeV_minus2=1e-6,max_degree=1)
    if spin==0:
        labels=dict(density=['S'],pseudoscalar=['P'],axial_current=['A'],mixed=['A','P'])[family]
        return ScalarCandidate(**common,blocks=tuple(ScalarBlock(direction=d,proton=p,neutron=n) for d,(p,n) in zip(labels,pairs)))
    labels=dict(density=[0],pseudoscalar=[1],axial_current=[3],mixed=[13,'AA'])[family]
    blocks=[FBlock(**({'contact':term(d)} if isinstance(d,str) else {'direction':d}),proton=p,neutron=n) for d,(p,n) in zip(labels,pairs)]
    return FCandidate(**common,blocks=tuple(blocks))


def complexity_cost(family):
    # Overall signal strength is profiled for every family. Common mass/delta/r
    # count identically, so omit their common additive cost. Penalty is a search
    # convention, not AIC/BIC, evidence, or an invariant basis complexity.
    return .15*(2 if family=='mixed' else 1)+.15*(2 if family=='mixed' else 1)


def energy_knots(card,grid):
    knots=list(grid);delta=card.delta_keV*1e-6
    for iso in nuclei('Xe'):
        ma=iso['nuclear_mass_GeV'];mu=ma*card.mass_GeV/(ma+card.mass_GeV)
        for v in ((card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS,(card.halo.vesc_kms-card.halo.vlab_kms)/C_KMS):
            disc=v*v-2*delta/mu
            if disc<0:continue
            for sign in (-1,1):
                for root in (-1,1):
                    q=mu*(sign*v+root*np.sqrt(disc))
                    if q>0:
                        e=q*q/(2*ma*KEV_GEV)
                        if grid[0]<e<grid[-1]:knots.append(e)
        if delta<0:
            e=-delta*mu/ma/KEV_GEV
            if grid[0]<e<grid[-1]:knots.append(e)
    return np.unique(knots)


def spin_weights(card,bank,grid,acceptance,tolerance=1e-5):
    """Positive Gauss integration split at response/nuclear knots and support.

    Same integration for both spins, with success conditional on independent
    order refinement. Prior trapezoid search is preserved, not rewritten.
    """
    knots=energy_knots(card,grid);lo,hi=knots[:-1],knots[1:];history=[];old=None
    rate=scalar_recoil_rate if isinstance(card,ScalarCandidate) else recoil_rate
    for order in (4,8,16):
        z,w=np.polynomial.legendre.leggauss(order)
        en=((hi+lo)[:,None]/2+(hi-lo)[:,None]/2*z).ravel()
        weights=((hi-lo)[:,None]/2*np.broadcast_to(w,(len(lo),order))).ravel()
        r,audit=rate(card,en,bank,return_audit=True);out=aggregate(grid,en,weights,r);norm=float(out@acceptance)
        if norm<=0:raise NotImplementedError('No accepted leading signal; closed support or exact cancellation')
        err=None if old is None else float(abs(out-old)@acceptance/norm)
        history.append(dict(order=order,relative_l1=err))
        if err is not None and err<tolerance:
            audit['quadrature']=dict(method='positive Gauss split at response/nuclear/halo endpoints',history=history,tolerance=tolerance)
            return out,audit
        old=out
    raise ArithmeticError('Spin comparison quadrature unresolved')


class SharedForward:
    def __init__(self,root):
        root=Path(root);path=root/'benchmarks/f_signal_kernels_20261013'
        manifest=json.loads((path/'manifest.json').read_text())
        if manifest['contract']!=kernel_contract(root):raise ValueError('Changed detector law')
        rows=[]
        for i in range(7):
            for j in range(7):
                p=path/f'node_{i}_{j}.npy'
                if sha(p)!=manifest['hashes'][p.name]:raise ValueError('Changed detector kernel')
                rows.append(np.load(p))
        self.logs=np.array(rows);self.offset=self.logs.max(axis=1)
        self.scaled=np.exp(self.logs-self.offset[:,None,:,:]).transpose(1,0,2,3).reshape(700,-1).copy()
        self.grid=load_prepared(root/'benchmarks/amplitude_campaign_20261011','moment_baseline')['nr_energy']
        self.acceptance=np.exp(logsumexp(self.logs[24],axis=(1,2)))
        self.bank=SpinBank(root/'benchmarks/f_spin_bank_20261013')
        self.hash=digest(manifest)

    def __call__(self,card,*,direct=False):
        weights,audit=spin_weights(card,self.bank,self.grid,self.acceptance)
        if direct:
            use=weights>0
            values=logsumexp(self.logs[:,use]+np.log(weights[use])[None,:,None,None],axis=1)
        else:
            # Common per-bin log scale prevents most underflow. Any underflowed
            # sum is recomputed with logsumexp, never replaced by a floor.
            sums=(weights@self.scaled).reshape(49,17,56)
            with np.errstate(divide='ignore'):values=np.log(sums)+self.offset
            for i in range(49):
                # Subnormal positive sums can already have lost logarithmic
                # accuracy before reaching zero. Recompute them too.
                bad=(sums[i]<1e-250)|~np.isfinite(values[i]);use=weights>0
                if bad.any():values[i][bad]=logsumexp(self.logs[i,use][:,bad]+np.log(weights[use])[:,None],axis=0)
        total=logsumexp(values,axis=(1,2));count=float(np.exp(total[24])*220*4710)
        if np.max(abs(np.exp(total-total[24])-1))>1e-10:raise ArithmeticError('Gain-dependent selected normalization')
        audit.update(reference_selected_count=count,signal_kernel_hash=self.hash)
        return LogTensor((values-total[:,None,None]).reshape(7,7,17,56),2),audit,weights


class FrozenExperiment:
    def __init__(self,root):
        self.root=Path(root);self.bank,self.inputs,self.cfg,self.spec,_=latest_bank(root)
        self.background_hash=self.bank['hash'];self.nt=[];self.at={};self.manifests={}
        for kind,folder in (('neutron','sm_neutron_bank_v1_20261015'),('atmospheric','atmospheric_bank_v3_20261015')):
            p=self.root/'benchmarks'/folder;manifest=json.loads((p/'manifest.json').read_text());self.manifests[kind]=manifest
            for name,h in manifest['outputs'].items():
                if sha(p/name)!=h:raise ValueError('Changed frozen '+kind+' bank')
                with np.load(p/name) as z:t=LogTensor.from_coefficients(z['coefficients'],2)
                if kind=='neutron':self.nt.append((Path(name).stem,t))
                else:self.at[Path(name).stem]=t
        self.nt.sort()
        self.event_hash=digest([s.model_dump(mode='json') for s in self.spec.samples])

    def make(self,tensor,scenario='neutron_tagged',counts=None):
        if scenario not in ('neutron_tagged','joint_SM'):raise ValueError('Undeclared background scenario')
        bank=dict(self.bank)
        bank['ordinary']=LogTensor.from_coefficients(np.concatenate([bank['ordinary'].coefficients,tensor.coefficients[:,:,None]],axis=2),2)
        bank['ordinary_keys']=list(bank['ordinary_keys'])+[KEY]
        bank['hash']=digest(dict(parent=self.bank['hash'],tensor=tensor.coefficients.tolist(),scenario=scenario))
        d=self.spec.model_dump(mode='json');free=scenario=='joint_SM'
        if free:_drop_aux(d,{'atmospheric_NR'})
        if counts is not None:
            counts=np.asarray(counts)
            if counts.shape!=(sum(len(s['counts']) for s in d['samples']),) or np.any(counts<0) or np.any(counts!=np.floor(counts)):
                raise ValueError('Toy requires all nonnegative integer sample counts')
            start=0
            for s in d['samples']:
                n=len(s['counts']);s['counts']=counts[start:start+n].astype(int).tolist();start+=n
                s['event_sample_id']='synthetic-spin-pilot/'+s['name']+'/'+digest(s['counts'])
            d['inference_tier']='synthetic_test'
            d['observations_kind']='synthetic'
            d['data_source_hash']=digest(dict(parent=d['data_source_hash'],counts=counts.tolist(),conditional=True))
            d['analysis_id']='synthetic-spin-pilot'
        keys=[f'band_{i}' for i in range(4)] if free else ['dune_with']
        engine=SMAlternativesLikelihood(ExperimentSpec.model_validate(d),bank,self.inputs,self.cfg,KEY,
            source_constraint=True,split_survival=free,atmospheric_tensors=[self.at[k] for k in keys],
            raw_science_yields=[self.manifests['atmospheric']['audit'][k]['raw_selected_count'] for k in keys] if free else [.11],
            free_bands=free,neutron_tensors=[t for _,t in self.nt],neutron_labels=[n for n,_ in self.nt])
        engine.signal_parent_hash=engine.likelihood_hash
        return engine


def replace_signal(engine,tensor,upper=100.):
    c=engine.bank['ordinary'].coefficients.copy();c[:,:,-1]=tensor.coefficients
    engine.bank['ordinary']=LogTensor.from_coefficients(c,2)
    engine.upper[engine.index['signal_strength']]=min(100.,upper)
    engine.likelihood_hash=digest(dict(parent=engine.signal_parent_hash,tensor=tensor.coefficients.tolist(),signal_upper=upper))
