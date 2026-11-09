"""Reuse verified physics controls for a transport-only continuation, explicitly."""
import json
import shutil
from pathlib import Path

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from cluster.prepare_ac_sm200_20261103 import sha


def reuse(root,prior,checks):
    root,prior,checks=map(lambda p:Path(p).resolve(),(root,prior,checks))
    source=source_fingerprint(root)
    if source!=source_fingerprint(prior):raise ValueError('Physics source differs; fresh validation required')
    ready=json.loads((prior/'logs/ac_sm200_preparation.json').read_text())
    validation=json.loads((prior/'logs/validation_summary.json').read_text())
    if (ready['status']!='passed' or ready['source_hash']!=source or ready['evaluator_version']!=EVALUATOR_VERSION
            or validation['status']!='passed' or validation['source_hash']!=source
            or not validation['source_unchanged'] or not validation['coverage_complete']
            or validation['failed'] or validation['skipped'] or validation['passed']!=validation['tests']):
        raise ValueError('Prior complete physics validation is not valid')
    if sha(prior/'deployment_manifest.json')!=ready['deployment_manifest_sha256']:
        raise ValueError('Prior deployment manifest changed')
    for rel,h in ready['evidence_sha256'].items():
        if sha(prior/rel)!=h:raise ValueError('Prior validation evidence changed: '+rel)
    for name in ('expected_experiment.json','expected_SM_experiment.json'):
        if (root/name).read_bytes()!=(prior/name).read_bytes():raise ValueError('Scientific inputs changed')
    for name in ('.venv-cluster','.venv-wimpydd','.validation-packages'):
        if ((root/name).exists() or (prior/name).exists()) and (root/name).resolve()!=(prior/name).resolve():
            raise ValueError('Validated environment changed')
    if checks.exists() or not checks.is_relative_to(root/'benchmarks/AC_SM200_checks'):
        raise ValueError('Invalid or existing control destination')
    original=prior/ready['checks'];shutil.copytree(original,checks)
    for name in ('matching','poles','fixed_forward','sm_profiles'):
        value=json.loads((checks/name/'summary.json').read_text())
        if value['status']!='passed' or value['source_hash']!=source:raise ValueError('Prior control differs')
    for name in ('validation_summary.json','pytest.xml'):
        shutil.copy2(prior/'logs'/name,root/'logs'/name)
    record=dict(mode='reused_verified_unchanged_physics',parent_project=str(prior),
        source_hash=source,evaluator_version=EVALUATOR_VERSION,tests=validation['tests'],
        validation_run_directory=validation['run_directory'],
        validation_summary_sha256=sha(root/'logs/validation_summary.json'),
        original_checks=str(original),copied_checks=str(checks),
        fresh_physics_tests=False,fresh_transport_regression_required=True,
        reason='Only operational proposal/context transport and continuation changed; science, inputs and environment match.')
    with (root/'logs/physics_validation_origin.json').open('x') as f:json.dump(record,f,indent=2)
    print(json.dumps(record),flush=True)
    return record


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','prior','checks'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();reuse(a.root,a.prior,a.checks)
