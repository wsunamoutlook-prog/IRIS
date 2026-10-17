"""Pure fixed-parameter evaluator; fitting and proposal policies live outside it."""
from typing import Literal
import numpy as np
from pydantic import Field
from .data_contract import validate_synthetic_dataset, Sha256
from . import EVALUATOR_VERSION
from .schemas import Strict, ModelSpec, digest
from .physics import recoil_rate, validate_physics, PhysicsError
from .matching import compile_model, TEMPLATE_VERSION
from .detector import convolve, RESPONSE_VERSION
from .likelihoods import profiled_nll, LIKELIHOOD_VERSION
from .constraints import evaluate as constraints


STAGES=('model_validation','amplitude_and_matching','nuclear_response_and_recoil',
        'detector_response','profiled_likelihood','applicable_constraints')


class StageArtifact(Strict):
    interface_version: Literal['1'] = '1'
    stage: Literal["model_validation","amplitude_and_matching","nuclear_response_and_recoil",
                   "detector_response","profiled_likelihood","applicable_constraints"]
    implementation_version: str = Field(min_length=1)
    input_hashes: tuple[Sha256,...] = Field(min_length=1)
    payload: dict
    @property
    def artifact_hash(self):return digest(self.model_dump(mode='json'))


def validate_dataset(dataset):
    if isinstance(dataset,dict) and dataset.get('inference_tier')!='synthetic_test':
        raise PhysicsError('missing_data','Experimental payload/likelihood not validated')
    d=validate_synthetic_dataset(dataset)
    return tuple(np.asarray(v,float) for v in (d.true_grid_keV,d.edges_keV,d.counts,d.background))


def evaluate_fixed(model: ModelSpec, dataset, backend=None, record_stages=True):
    """Same model/data/backend bytes give same output; no RNG, clock or optimizer.
    Stage hashes link mathematical outputs; no event-data uploads or LLM calls.
    """
    if not isinstance(model,ModelSpec):raise ValueError("ModelSpec required")
    model=ModelSpec.model_validate(model.model_dump(mode="python"))
    e,edges,n,b=validate_dataset(dataset)
    artifacts=[];previous=model.model_hash
    def stage(name,version,payload,extra=()):
        nonlocal previous
        if not record_stages:return
        item=StageArtifact(stage=name,implementation_version=version,input_hashes=(previous,*extra),payload=payload)
        previous=item.artifact_hash
        artifacts.append({**item.model_dump(mode='json'),'artifact_hash':previous})
    validate_physics(model)
    identity=dict(analysis_id=dataset['analysis_id'],inference_tier='synthetic_test',
                  dataset_hash=dataset['dataset_hash'],evaluator_version=EVALUATOR_VERSION)
    stage('model_validation','schema-1',{'model':model.canonical(),'status':'supported_in_declared_scope',
                                      'evaluation_identity':identity})
    nr,matching=compile_model(model)
    stage('amplitude_and_matching',TEMPLATE_VERSION,matching)
    if backend is None:
        if dataset.get('target','natural_xenon')!='natural_xenon' or dataset.get('nuclear_backend','helm')!='helm':
            raise PhysicsError('unsupported_matching','Dataset requires its declared nuclear backend')
        rate=recoil_rate(e,nr);backend_hash=digest({'backend':'helm','version':EVALUATOR_VERSION})
    else:
        if dataset.get('target')!=backend.target or dataset.get('nuclear_response_hash')!=backend.response_hash:
            raise PhysicsError('unsupported_matching','Dataset target/nuclear-response hash mismatch')
        rate=backend.rate(e,nr);backend_hash=backend.response_hash
    reliability=backend.reliability(nr) if backend is not None and hasattr(backend,'reliability') else dict(
        status='analytic_Helm_approximation',precision_inference_eligible=False,
        reason='Independent implementation checks do not certify nuclear-model or experimental precision')
    stage('nuclear_response_and_recoil',EVALUATOR_VERSION,
          {'energy_keV_nr':e.tolist(),'rate_events_kg_day_keV_nr':rate.tolist(),'nr_hash':nr.model_hash,
           'nuclear_reliability':reliability},(backend_hash,))
    signal=convolve(e,rate,edges,dataset['exposure_kg_day'],dataset['sigma_keV'])
    stage('detector_response',RESPONSE_VERSION,{'signal_by_bin':signal.tolist(),'signal_total':float(signal.sum())},(dataset['dataset_hash'],))
    aux=dataset['background_aux_observation'];sigma=dataset['background_aux_sigma']
    nll,scale=profiled_nll(n,signal,b,aux,sigma)
    null,b0=profiled_nll(n,np.zeros_like(b),b,aux,sigma)
    if not np.isfinite(nll):
        raise PhysicsError('zero_likelihood','Model assigns zero probability to the observed counts')
    if not np.isfinite(null):
        raise PhysicsError('undefined_comparison','Background null has zero likelihood; finite ratio unavailable')
    out=dict(model_hash=model.model_hash,nr_hash=nr.model_hash,matching=matching,
        analysis_id=dataset.get('analysis_id','synthetic-xe-v1'),inference_tier='synthetic_test',
        dataset_hash=dataset['dataset_hash'],evaluator_version=EVALUATOR_VERSION,backend_hash=backend_hash,
        nll=nll,nll_background=null,delta_logL_vs_background=null-nll,background_scale=scale,
        background_null_scale=b0,signal_by_bin=signal.tolist(),signal_total=float(signal.sum()),
        background_by_bin=(b*scale).tolist(),expected_by_bin=(signal+b*scale).tolist(),
        global_pvalue=None,nuclear_reliability=reliability)
    stage('profiled_likelihood',LIKELIHOOD_VERSION,{k:out[k] for k in ('nll','nll_background','delta_logL_vs_background','background_scale','background_null_scale',
          'background_by_bin','expected_by_bin','global_pvalue')})
    if record_stages:
        coverage=constraints(model)
        stage('applicable_constraints','coverage-v2',{'constraints':coverage,'status':'incomplete_coverage'})
        out.update(constraints=coverage,stages=artifacts,result_hash=previous)
        verify_evaluation(out)
    return out



def verify_stages(artifacts, model_hash):
    if len(artifacts)!=len(STAGES):raise ValueError('Incomplete stage hash chain')
    previous=model_hash
    for index,row in enumerate(artifacts):
        d=dict(row);expected=d.pop('artifact_hash')
        item=StageArtifact.model_validate(d)
        expected_inputs=2 if index in (2,3) else 1
        if item.stage!=STAGES[index] or len(item.input_hashes)!=expected_inputs:
            raise ValueError('Invalid stage order or input hash arity')
        if item.input_hashes[0]!=previous or item.artifact_hash!=expected:
            raise ValueError('Broken stage hash chain')
        previous=expected
    if digest(artifacts[0]['payload']['model'])!=model_hash:
        raise ValueError('Stage model content does not match trusted model hash')
    return previous


def verify_evaluation(result, dataset=None):
    """Check complete stage chain and duplicated summary fields, without recalculation.
    Optional dataset binds the claimed analysis identity to independently supplied data.
    """
    if result['inference_tier']!='synthetic_test':raise ValueError('Unvalidated inference tier')
    stages=result['stages']
    end=verify_stages(stages,result['model_hash'])
    if end!=result['result_hash']:raise ValueError('Evaluation result hash mismatch')
    identity=stages[0]['payload'].get('evaluation_identity')
    if identity!={k:result[k] for k in ('analysis_id','inference_tier','dataset_hash','evaluator_version')}:
        raise ValueError('Evaluation identity mismatch')
    if stages[1]['payload']!=result['matching'] or stages[1]['payload']['nr_hash']!=result['nr_hash']:
        raise ValueError('Matching summary mismatch')
    if stages[2]['implementation_version']!=result['evaluator_version']:
        raise ValueError('Evaluator version mismatch')
    if stages[2]['payload']['nr_hash']!=result['nr_hash'] or stages[2]['input_hashes'][1]!=result['backend_hash']:
        raise ValueError('Nuclear response identity mismatch')
    if 'nuclear_reliability' in stages[2]['payload'] and stages[2]['payload']['nuclear_reliability']!=result.get('nuclear_reliability'):
        raise ValueError('Nuclear reliability summary mismatch')
    if stages[3]['input_hashes'][1]!=result['dataset_hash']:
        raise ValueError('Detector dataset hash mismatch')
    for key in ('signal_by_bin','signal_total'):
        if stages[3]['payload'][key]!=result[key]:raise ValueError('Detector summary mismatch')
    for key,value in stages[4]['payload'].items():
        if result[key]!=value:raise ValueError('Likelihood summary mismatch')
    if stages[5]['payload']['constraints']!=result['constraints']:
        raise ValueError('Constraint summary mismatch')
    if dataset is not None:
        d=validate_synthetic_dataset(dataset)
        if d.dataset_hash!=result['dataset_hash'] or d.analysis_id!=result['analysis_id']:
            raise ValueError('Independent dataset identity mismatch')
    return end
