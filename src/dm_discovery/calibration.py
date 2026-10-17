"""Bounded parametric-bootstrap smoke of the complete finite search algorithm.
Conditional synthetic null (true background scale=1); not nuisance-uniform coverage.
"""
import json
from pathlib import Path
import uuid
from datetime import datetime,timezone
import numpy as np
from scipy.stats import beta
from langsmith import tracing_context
from .schemas import ScanConfig,digest
from .storage import Store,write_json
from .detector import synthetic_dataset
from .grammar import proposals
from .search import build_graph,source_fingerprint,snapshot_sources
from . import EVALUATOR_VERSION


def bootstrap_dataset(base,rng,toy_index):
    d=dict(base)
    d['counts']=rng.poisson(np.array(d['background'])).tolist()
    d['background_aux_observation']=float(rng.normal(1,d['background_aux_sigma']))
    d['injection_scale']=0.;d['injection_signal']=[0.]*len(d['background'])
    d['bootstrap']={'toy_index':toy_index,'true_background_scale':1.,'null_signal':0.,
                    'seed_stream':'PCG64 from calibration seed'}
    d.pop('dataset_hash',None);d['dataset_hash']=digest(d)
    return d


def search_statistic(config,dataset,directory,source_hash,backend=None):
    directory.mkdir(parents=True)
    write_json(directory/'dataset.json',dataset,True)
    store=Store(directory)
    graph=build_graph(store,config,dataset,directory,source_hash,backend)
    try:
        for i,m in enumerate(proposals(config.seed,config.grammar)[:config.max_proposals],1):
            with tracing_context(enabled=False):
                graph.invoke(dict(model=m.model_dump(mode='json'),attempt=dict(attempt_id=i,status='pending',stages=[],
                    inference_tier='synthetic_test',analysis_id=config.analysis_id,dataset_hash=dataset['dataset_hash'],
                    evaluator_version=EVALUATOR_VERSION,seed=config.seed+i)),config={'recursion_limit':30})
        rows=store.records()
    finally:store.close()
    if any(r['status'] not in ('completed','unsupported_matching') for r in rows):
        raise ValueError('Incomplete/numerically failed search cannot enter calibration')
    completed=[r for r in rows if r['status']=='completed']
    if not completed:raise ValueError('No evaluated model in calibration')
    result=dict(test_statistic=max(0.,2*max(r['delta_logL_vs_background'] for r in completed)),
        statuses=[r['status'] for r in rows],models=len(completed),
        physics_calls=len((directory/'physics_calls.jsonl').read_text().splitlines()),
        best_attempt=min(completed,key=lambda r:r['nll_best'])['attempt_id'])
    write_json(directory/'search_result.json',result,True)
    return result


def run_calibration(root,raw):
    raw=dict(raw);count=raw.pop('background_toys')
    if type(count)!=int or not 1<=count<=100:raise ValueError('Require 1..100 bounded background toys')
    cfg=ScanConfig.model_validate(raw)
    if cfg.inference_tier!='synthetic_test' or cfg.toys!=0:raise ValueError('Calibration requires synthetic tier and toys: 0')
    if (count+1)*cfg.max_physics_calls>20000:raise ValueError('Calibration budget exceeds 20000 physics calls')
    root=Path(root).resolve();source=source_fingerprint(root)
    gate=json.loads((root/'logs/validation_summary.json').read_text())
    if gate.get('status')!='passed' or gate.get('source_hash')!=source:raise ValueError('Run validate first')
    if cfg.max_proposals>len(proposals(cfg.seed,cfg.grammar)):raise ValueError('Calibration must name an available finite search')
    backend=None
    if cfg.nuclear_backend=='wimpydd_archive':
        from .nuclear_backend import prepare_archive
        backend=prepare_archive(root,np.linspace(.05,38,512),cfg.target)
    observed=synthetic_dataset(cfg.seed,cfg.exposure_kg_day,cfg.injection_scale,backend,cfg.analysis_id)
    out=root/'calibrations'/'synthetic_test'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8])
    out.mkdir(parents=True);snapshot_sources(root,out)
    manifest=dict(status='running',config=cfg.model_dump(),background_toys=count,source_hash=source,
        analysis_id=cfg.analysis_id,dataset_hash=observed['dataset_hash'],evaluator_version=EVALUATOR_VERSION,
        inference_tier='synthetic_test',rng_seed=cfg.seed+200000,optimizer_seed_policy='same seeds for observed and each toy',
        definition='max over declared finite model list of 2*(profiled null NLL - finite-budget fitted NLL), floored at zero')
    write_json(out/'manifest.json',manifest)
    try:
        obs=search_statistic(cfg,observed,out/'observed',source,backend)
        rng=np.random.default_rng(cfg.seed+200000);results=[]
        for k in range(count):
            data=bootstrap_dataset(observed,rng,k)
            result=search_statistic(cfg,data,out/f'toy_{k:04d}',source,backend)
            if result['statuses']!=obs['statuses']:raise ValueError('Unequal model coverage across toys')
            results.append(result)
            print(json.dumps({'calibration_toy':k+1,'of':count,'statistic':result['test_statistic']}),flush=True)
        exceed=sum(r['test_statistic']>=obs['test_statistic'] for r in results)
        summary=dict(observed=obs,background_toys=count,exceedances=exceed,p_plus_one=(exceed+1)/(count+1),
            binomial_95_interval=[0. if exceed==0 else float(beta.ppf(.025,exceed,count-exceed+1)),
                1. if exceed==count else float(beta.ppf(.975,exceed+1,count-exceed))],
            resolution_floor=1/(count+1),toy_results=results,
            total_physics_calls=obs['physics_calls']+sum(r['physics_calls'] for r in results),
            interpretation='Full finite-search synthetic engineering calibration at background scale=1. Not LZ significance, not uniform nuisance coverage, not unrestricted theory-search significance.')
        write_json(out/'summary.json',summary,True)
        manifest.update(status='completed',total_physics_calls=summary['total_physics_calls'])
    except BaseException as exc:
        manifest.update(status='failed',reason=str(exc));raise
    finally:write_json(out/'manifest.json',manifest)
    return {'output_dir':str(out),**manifest,'p_plus_one':summary['p_plus_one']}
