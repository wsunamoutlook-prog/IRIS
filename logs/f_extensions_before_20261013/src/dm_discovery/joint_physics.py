"""Bounded one-parameter physical fit using the existing joint likelihood.
Same portal point -> recoil spectrum -> exclusive detector samples -> profile.
Uses existing Store, durable journals, run lock, source gate and best-point resume.
"""
from pathlib import Path
from typing import Literal
import json, os, uuid
import numpy as np
from pydantic import Field, StrictInt, model_validator
from scipy.optimize import minimize_scalar
from . import EVALUATOR_VERSION
from .schemas import Strict,digest
from .sm_portal import HiggsPortalSpec,compile_portal,PORTAL_VERSION
from .physics import recoil_rate,PhysicsError
from .detector import response_matrix,RESPONSE_VERSION
from .joint_likelihood import JointLikelihood,JointLikelihoodSpec,JOINT_LIKELIHOOD_VERSION
from .search import source_fingerprint,snapshot_sources,utc,BudgetReached
from .storage import Store,write_json,read_jsonl,run_lock

JOINT_PHYSICS_VERSION='portal-physical-joint-fit-v1'


class JointPhysicalConfig(Strict):
    analysis_id: str = 'round5-higgs-portal-two-exclusive-samples'
    inference_tier: Literal['synthetic_test'] = 'synthetic_test'
    model: HiggsPortalSpec = HiggsPortalSpec()
    fit_parameter: Literal['wilson'] = 'wilson'
    bounds: tuple[float,float] = (0.,.8)
    seed: StrictInt = 20260914
    exposure_kg_day: float = Field(default=50000.,gt=0,le=1e6)
    max_physics_calls: StrictInt = Field(default=60,ge=12,le=100)
    profile_max_evaluations: StrictInt = Field(default=300,ge=10,le=1000)
    optimizer_x_tolerance: float = Field(default=1e-5,ge=1e-7,le=.001)
    derivative_step: float = Field(default=1e-4,ge=1e-5,le=.001)
    derivative_tolerance: float = Field(default=.01,gt=0,le=.1)

    @model_validator(mode='after')
    def valid(self):
        if not 0==self.bounds[0]<self.bounds[1]<=1:raise ValueError('Require [0,Cmax<=1] including the null')
        if not self.bounds[0]<=self.model.wilson<=self.bounds[1]:raise ValueError('Injection outside fit domain')
        for C in self.bounds:HiggsPortalSpec.model_validate({**self.model.model_dump(),'wilson':C})
        if self.model.applicability!='ground_state_nuclei_one_body_coherent_Helm':
            raise ValueError('Joint physical benchmark is the independently checked Helm O1 subspace')
        return self


def grids():return np.linspace(.05,38,512),np.linspace(2,30,15)


def selection_kernels():
    energy,edges=grids()
    base=response_matrix(energy,edges,.7)
    science=.65+.15*np.tanh((energy-12)/6)
    return energy,edges,np.array([base*science,base*(1-science)])


def predict(config,wilson):
    point=HiggsPortalSpec.model_validate({**config.model.model_dump(mode='json'),'wilson':float(wilson)})
    nucleon,nr,matching=compile_portal(point)
    energy,edges,kernels=selection_kernels()
    rate=recoil_rate(energy,nr)
    signal=config.exposure_kg_day*np.trapezoid(kernels*rate,energy,axis=2)
    return dict(source_model=point.model_dump(mode='json'),source_model_hash=point.model_hash,
      matching=matching,nr_hash=nr.model_hash,energy_keV=energy.tolist(),rate_events_kg_day_keV=rate.tolist(),
      signal_counts=signal.tolist(),response_hash=digest(kernels.tolist()),
      support='synthetic source explicitly defined on [.05,38] keV; not a complete experimental spectrum')


def generate_dataset(config):
    injection=predict(config,config.model.wilson)
    energy,edges,kernels=selection_kernels()
    rng=np.random.default_rng(config.seed)
    counts=np.zeros((2,len(edges)-1),dtype=int);events=[]
    # Positive trapezoid weights define a finite synthetic true-energy source.
    weights=np.zeros(len(energy));weights[:-1]+=np.diff(energy)/2;weights[1:]+=np.diff(energy)/2
    means=weights*np.array(injection['rate_events_kg_day_keV'])*config.exposure_kg_day
    raw_counts=rng.poisson(means)
    serial=0
    for i,number in enumerate(raw_counts):
        probabilities=kernels[:,:,i].ravel()
        selected=rng.multinomial(number,np.r_[probabilities,1-probabilities.sum()])
        for cell,number_selected in enumerate(selected[:-1]):
            sample,bin_index=divmod(cell,len(edges)-1)
            counts[sample,bin_index]+=number_selected
            for _ in range(number_selected):
                events.append(dict(id=f'signal-{serial}',sample=sample,bin=bin_index,true_cell=i));serial+=1
    centers=(edges[:-1]+edges[1:])/2
    beta=np.array([4*np.exp(-centers/14)+.2,7*np.exp(-centers/18)+.4])
    gamma=np.array([1.2*np.exp(-centers/24)+.1,.35*np.exp(-centers/24)+.05])
    for label,means_by_bin in [('beta',beta),('gamma',gamma)]:
        total=rng.poisson(means_by_bin.sum())
        cells=rng.multinomial(total,means_by_bin.ravel()/means_by_bin.sum())
        serial=0
        for cell,number in enumerate(cells):
            sample,bin_index=divmod(cell,len(edges)-1);counts[sample,bin_index]+=number
            for _ in range(number):
                events.append(dict(id=f'{label}-{serial}',sample=sample,bin=bin_index));serial+=1
    cov=np.array([[.04,.012],[.012,.09]])
    aux=rng.multivariate_normal([1.,1.],cov)
    d=dict(analysis_id=config.analysis_id,inference_tier='synthetic_test',generator_version=JOINT_PHYSICS_VERSION,
      config_hash=digest(config.model_dump(mode='json')),seed=config.seed,counts=counts.tolist(),events=events,
      background_beta=beta.tolist(),background_gamma=gamma.tolist(),aux_observation=aux.tolist(),aux_covariance=cov.tolist(),
      injection=injection,response_hash=injection['response_hash'],exposure_kg_day=config.exposure_kg_day,
      raw_signal_events=int(raw_counts.sum()),detected_signal_events=sum(e['id'].startswith('signal-') for e in events),
      sample_relation='Exclusive science/control thinning of one Poisson source; nonzero control signal leakage; auxiliary generated independently',
      energy_support='Finite synthetic source [.05,38] keV; no unmodelled experimental tail assumption')
    d['dataset_hash']=digest(d)
    validate_dataset(d,config)
    return d


def validate_dataset(data,config):
    d=dict(data);claimed=d.pop('dataset_hash')
    if digest(d)!=claimed or data['config_hash']!=digest(config.model_dump(mode='json')):
        raise ValueError('Joint physical dataset/config hash mismatch')
    if data['inference_tier']!='synthetic_test' or data['analysis_id']!=config.analysis_id:raise ValueError('Unvalidated analysis identity')
    events=data['events'];ids=[e['id'] for e in events]
    if len(set(ids))!=len(ids):raise ValueError('Repeated event in exclusive samples')
    counts=np.zeros((2,14),dtype=int)
    for event in events:
        if type(event['sample'])!=int or type(event['bin'])!=int or not 0<=event['sample']<2 or not 0<=event['bin']<14:
            raise ValueError('Invalid event assignment')
        counts[event['sample'],event['bin']]+=1
    if counts.tolist()!=data['counts']:raise ValueError('Counts do not match exclusive event assignments')
    _,_,kernels=selection_kernels()
    if digest(kernels.tolist())!=data['response_hash']:raise ValueError('Response mismatch')
    make_engine(config,data,np.zeros((2,14)))  # strict observed/auxiliary/template validation


def make_engine(config,data,signal):
    samples=[]
    for i,name in enumerate(['science','control']):
        samples.append(dict(name=name,event_sample_id=f"{data['dataset_hash']}-{name}",counts=data['counts'][i],
          signal_expected_counts=np.asarray(signal[i]).tolist(),exposure_kg_day=config.exposure_kg_day,
          template_convention='expected_counts_including_exposure_and_selection',bin_independence='disjoint_poisson_bins',
          backgrounds=[dict(name='beta',nuisance='shared_beta',expected_counts=data['background_beta'][i]),
                       dict(name='gamma',nuisance='shared_gamma',expected_counts=data['background_gamma'][i])]))
    spec=JointLikelihoodSpec.model_validate(dict(analysis_id=config.analysis_id,inference_tier='synthetic_test',
      sample_independence='conditionally_independent_disjoint_event_samples',samples=samples,
      nuisances=[dict(name=n,lower=0.,upper=5.) for n in ['shared_beta','shared_gamma']],
      auxiliary=dict(names=['shared_beta','shared_gamma'],observation=data['aux_observation'],covariance=data['aux_covariance'],
                     independence='independent_of_event_samples')))
    return JointLikelihood(spec)


def evaluate_joint(config,data,wilson):
    prediction=predict(config,wilson)
    profile=make_engine(config,data,prediction['signal_counts']).profile(1.,max_evaluations=config.profile_max_evaluations)
    payload=dict(analysis_id=config.analysis_id,inference_tier='synthetic_test',dataset_hash=data['dataset_hash'],
      evaluator_version=EVALUATOR_VERSION,joint_physics_version=JOINT_PHYSICS_VERSION,likelihood_version=JOINT_LIKELIHOOD_VERSION,
      physics=prediction,profile=profile.model_dump(mode='json'),global_pvalue=None)
    payload['result_hash']=digest(payload)
    return payload


def append(path,row):
    with path.open('a') as f:
        f.write(json.dumps(row,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())


def optimize_joint(config,data,directory,source):
    """One continuous upstream Wilson parameter; never independently vary derived pn.
    Journal reservation occurs before BOTH physical prediction and nuisance fit.
    """
    validate_dataset(data,config)
    calls=read_jsonl(directory/'physics_calls.jsonl');rows=read_jsonl(directory/'parameter_evaluations.jsonl')
    context=digest(dict(config=config.model_dump(mode='json'),data=data['dataset_hash'],source=source,version=JOINT_PHYSICS_VERSION))
    for i,c in enumerate(calls,1):
        if c.get('call')!=i or c.get('attempt_id')!=1 or c.get('context')!=context:raise RuntimeError('Joint reservation identity mismatch')
    cache={};seen=set()
    for row in rows:
        i=row['physics_call'];C=row['wilson'];value=row['nll']
        if type(i)!=int or not 1<=i<=len(calls) or i in seen or not config.bounds[0]<=C<=config.bounds[1]:
            raise RuntimeError('Invalid joint persisted point')
        seen.add(i)
        if calls[i-1]['key']!=digest([context,C]) or row['cache_key']!=calls[i-1]['key']:raise RuntimeError('Joint point does not match reservation')
        if row['status']=='valid':
            if not np.isfinite(value):raise RuntimeError('Nonfinite saved joint NLL')
            cache[C]=value
    best=min(cache,key=cache.get) if cache else None
    before=len(calls);new_rows=[];artifacts={}
    def compute(C,final=False,diagnostic=False):
        nonlocal best
        C=float(C)
        if not config.bounds[0]<=C<=config.bounds[1]:raise ValueError('Outside declared upstream parameter bounds')
        if not final and C in cache:return cache[C]
        reserve=0 if final else 1 if diagnostic else 4
        if len(calls)>=config.max_physics_calls-reserve:raise BudgetReached()
        call=dict(call=len(calls)+1,attempt_id=1,key=digest([context,C]),context=context,wilson=C,time=utc())
        append(directory/'physics_calls.jsonl',call);calls.append(call)
        result=evaluate_joint(config,data,C)
        valid=result['profile']['converged'];nll=result['profile']['evaluation']['nll'] if valid else None
        row=dict(attempt_id=1,physics_call=call['call'],cache_key=call['key'],wilson=C,nll=nll,
          status='valid' if valid else 'profile_not_converged',final_recheck=final,
          physical_mass_GeV=result['physics']['matching']['derived']['physical_mass_GeV'],
          c1p=result['physics']['matching']['derived']['c1p_GeV_minus2'],c1n=result['physics']['matching']['derived']['c1n_GeV_minus2'],
          signal_totals=np.sum(result['physics']['signal_counts'],axis=1).tolist(),
          statistics_evaluations=result['profile']['evaluations']+result['profile']['result_evaluations'],
          result_hash=result['result_hash'])
        append(directory/'parameter_evaluations.jsonl',row);new_rows.append(row)
        if not valid:raise PhysicsError('profile_not_converged','Inner joint nuisance fit failed; cannot use NLL as physics score')
        cache[C]=nll
        if best is None or nll<cache[best]:best=C
        if final:
            write_json(directory/'evaluations'/f'{result["result_hash"]}.json',result,True)
            artifacts.update(path=f'evaluations/{result["result_hash"]}.json',result_hash=result['result_hash'])
        return nll
    optimizer_success=False;optimizer_message='not_run';slope=None
    try:
        compute(config.bounds[0]);compute(config.bounds[1])
        opt=minimize_scalar(compute,bounds=config.bounds,method='bounded',
                            options={'xatol':config.optimizer_x_tolerance,'maxiter':config.max_physics_calls})
        optimizer_success=bool(opt.success);optimizer_message=str(opt.message)
        center=best;step=config.derivative_step
        left=max(config.bounds[0],center-step);right=min(config.bounds[1],center+step)
        slope=(compute(right,diagnostic=True)-compute(left,diagnostic=True))/(right-left)
        if center==config.bounds[0]:slope=min(0.,slope)
        elif center==config.bounds[1]:slope=max(0.,slope)
    except BudgetReached:optimizer_message='budget_exhausted; preserving best persisted point'
    if best is None:raise PhysicsError('budget_exhausted','No valid joint physical point')
    final_nll=compute(best,final=True)
    if 0. not in cache:raise PhysicsError('budget_exhausted','Null not evaluated')
    all_rows=rows+new_rows
    converged=optimizer_success and slope is not None and abs(slope)<=config.derivative_tolerance
    return dict(attempt_id=1,status='completed' if converged else 'review_required',converged=converged,
      analysis_id=config.analysis_id,dataset_hash=data['dataset_hash'],inference_tier='synthetic_test',
      evaluator_version=EVALUATOR_VERSION,joint_physics_version=JOINT_PHYSICS_VERSION,
      likelihood_version=JOINT_LIKELIHOOD_VERSION,nll_best=final_nll,nll_background=cache[0.],
      delta_logL_vs_background=cache[0.]-final_nll,best_parameters={'wilson':best},global_pvalue=None,
      optimizer_success=optimizer_success,optimizer_message=optimizer_message,projected_profile_derivative=slope,
      derivative_tolerance=config.derivative_tolerance,finite_search_global_optimum_certified=False,
      physical_parameter_bounds=config.bounds,evaluator_artifact=artifacts,
      physics_calls=len(calls),physics_calls_this_invocation=len(calls)-before,
      statistics_evaluations=sum(r['statistics_evaluations'] for r in all_rows),parameter_samples=len(all_rows),
      resume_state=dict(policy='best_point_resume',prior_reserved_calls=before,restored_valid_points=sum(r['status']=='valid' for r in rows),optimizer_state_restored=False),
      invalid_parameter_points=sum(r['status']!='valid' for r in all_rows))


def run_joint_physics(root,config,resume=None):
    root=Path(root).resolve();source=source_fingerprint(root)
    gate=json.loads((root/'logs/validation_summary.json').read_text())
    if gate.get('status')!='passed' or gate.get('source_hash')!=source:raise ValueError('Run validate first; stale/failed source gate')
    if resume and (Path(resume).name!=resume or resume in ('.','..')):raise ValueError('Invalid resume id')
    name=resume or utc().replace(':','').replace('-','').split('.')[0]+'Z-'+uuid.uuid4().hex[:8]
    directory=root/'joint_physics_runs'/'synthetic_test'/name
    if resume and not directory.is_dir():raise ValueError('Resume run does not exist')
    directory.mkdir(parents=True,exist_ok=bool(resume))
    with run_lock(directory):
        if resume:
            manifest=json.loads((directory/'manifest.json').read_text())
            if manifest['source_hash']!=source or manifest['config']!=config.model_dump(mode='json'):
                raise ValueError('Joint resume source/config changed')
            data=json.loads((directory/'dataset.json').read_text());validate_dataset(data,config)
            if data['dataset_hash']!=manifest['dataset_hash']:raise ValueError('Joint resume dataset changed')
        else:
            data=generate_dataset(config);write_json(directory/'dataset.json',data,True)
            manifest=dict(status='running',source_hash=source,config=config.model_dump(mode='json'),
              dataset_hash=data['dataset_hash'],analysis_id=config.analysis_id,inference_tier='synthetic_test',
              evaluator_version=EVALUATOR_VERSION,joint_physics_version=JOINT_PHYSICS_VERSION,
              data_generation_physics_calls=1,llm_calls=0,api_cost_usd=0)
            protocol=dict(evaluator=EVALUATOR_VERSION,likelihood=JOINT_LIKELIHOOD_VERSION,
              generator=JOINT_PHYSICS_VERSION,nuisance='correlated Gaussian generated independently; jointly profiled',
              model='one d5 scalar Higgs portal',config=config.model_dump(mode='json'),
              optimizer='bounded scalar + endpoints + derivative + fresh recheck',resume='best_point_resume',
              seed_protocol='PCG64(config.seed), no cross-dataset memory',calibration_status='not_calibrated')
            manifest['calibration_protocol']=protocol;manifest['calibration_protocol_hash']=digest(protocol)
            write_json(directory/'manifest.json',manifest)
        snapshot_sources(root,directory)
        write_json(directory/'preflight.json',dict(data='verified_synthetic_exclusive_event_assignment',
          signal='SM CP-even d5 -> LO SS -> Helm natural-Xe O1 elastic; checked each point',
          detector='synthetic finite source [.05,38]keV, mutually exclusive response kernels; leakage calculated',
          inference='joint Poisson+single correlated auxiliary; not calibrated for discovery',global_pvalue=None))
        store=Store(directory)
        try:
            store.recover()
            if store.records():return dict(output_dir=str(directory),**store.records()[0],already_completed=True)
            result=optimize_joint(config,data,directory,source)
            store.commit(result)
            manifest.update(status=result['status'],physics_calls=result['physics_calls'],statistics_evaluations=result['statistics_evaluations'])
            write_json(directory/'manifest.json',manifest)
            return dict(output_dir=str(directory),**result)
        except BaseException as exc:
            manifest.update(status='interrupted' if isinstance(exc,KeyboardInterrupt) else 'failed',reason=str(exc))
            write_json(directory/'manifest.json',manifest);raise
        finally:store.close()
