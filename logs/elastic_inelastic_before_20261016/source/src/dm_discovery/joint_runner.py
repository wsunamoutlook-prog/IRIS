"""Bounded local runner for the standalone synthetic joint likelihood component."""
from datetime import datetime,timezone
from pathlib import Path
import json
import uuid
from typing import Annotated
from pydantic import Field, StrictInt
from .schemas import Strict,digest
from .joint_likelihood import JointLikelihood,JointLikelihoodSpec,JOINT_LIKELIHOOD_VERSION
from .storage import write_json
from .search import source_fingerprint,snapshot_sources


class JointRunConfig(Strict):
    spec: JointLikelihoodSpec
    signal_strengths: tuple[Annotated[float,Field(ge=0,strict=True)],...] = Field(min_length=1,max_length=50)
    max_evaluations: Annotated[StrictInt,Field(ge=3,le=1000)] = 300
    max_iterations: Annotated[StrictInt,Field(ge=1,le=1000)] = 200


def run_joint(root,config):
    root=Path(root).resolve();source=source_fingerprint(root)
    gate=json.loads((root/'logs/validation_summary.json').read_text())
    if gate.get('status')!='passed' or gate.get('source_hash')!=source:
        raise ValueError('Run validate first; source gate stale or failed')
    engine=JointLikelihood(config.spec)
    directory=root/'joint_runs'/'synthetic_test'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8])
    directory.mkdir(parents=True)
    snapshot_sources(root,directory)
    write_json(directory/'config.json',config.model_dump(mode='json'),True)
    manifest=dict(status='running',analysis_id=config.spec.analysis_id,dataset_hash=config.spec.dataset_hash,
        inference_tier='synthetic_test',evaluator_version=JOINT_LIKELIHOOD_VERSION,
        source_hash=source,config_hash=digest(config.model_dump(mode='json')),physics_calls=0,
        interpretation='Fixed count templates; signal strengths evaluated on declared grid. No physical parameter fit, experimental inference or significance.')
    write_json(directory/'manifest.json',manifest)
    results=[]
    try:
        for index,strength in enumerate(config.signal_strengths):
            result=engine.profile(strength,max_evaluations=config.max_evaluations,max_iterations=config.max_iterations)
            payload=result.model_dump(mode='json')
            write_json(directory/f'profile_{index:03d}.json',payload,True)
            results.append(payload)
        manifest.update(status='completed' if all(r['converged'] for r in results) else 'review_required',
            profiles=len(results),converged_profiles=sum(r['converged'] for r in results),
            optimizer_evaluations=sum(r['evaluations'] for r in results),
            result_evaluations=sum(r['result_evaluations'] for r in results))
        write_json(directory/'summary.json',dict(analysis_id=config.spec.analysis_id,
            inference_tier='synthetic_test',dataset_hash=config.spec.dataset_hash,
            profiles=[dict(signal_strength=r['evaluation']['signal_strength'],nll=r['evaluation']['nll'],
                nuisance_values=r['evaluation']['nuisance_values'],status=r['status'],
                projected_gradient_inf_norm=r['projected_gradient_inf_norm']) for r in results]),True)
    except BaseException as exc:
        manifest.update(status='failed',reason=str(exc));raise
    finally:write_json(directory/'manifest.json',manifest)
    return dict(output_dir=str(directory),**manifest)
