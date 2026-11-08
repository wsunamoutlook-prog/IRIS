"""Bind fresh A400 checks to an explicit output, source, inputs and budget."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from cluster.a_de400_20261030 import config,context_factory,VERSION
from cluster.ac_shared_schedule import make_schedule
from dm_discovery import joint_search as js
from dm_discovery.three_spin_policy import inventory as load_inventory
from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator


def check_record(root,out,rounds,record):
    root,out=Path(root).resolve(),Path(out).resolve()
    if (record.get('status')!='passed' or record.get('protocol')!=VERSION
            or record.get('prepared_output')!=str(out)
            or record.get('config')!=config(rounds).model_dump(mode='json')
            or record.get('source_hash')!=js.source_fingerprint(root)):
        raise ValueError('A400 preparation source/output/budget mismatch')
    validation=json.loads((root/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=record['source_hash']:
        raise ValueError('Current-source full validation is required')
    manifest=json.loads((root/'deployment_manifest.json').read_text())
    if js.digest(manifest)!=record['manifest_hash']:raise ValueError('Deployment manifest changed')
    paths={};base=root/'benchmarks/A_DE400_checks'
    for name in ('inventory','poles','fixed'):
        path=(root/record['artifact_paths'][name]).resolve()
        if not path.is_relative_to(base.resolve()) or not base.resolve().is_relative_to(root):
            raise ValueError('A400 check path escapes isolated checkout')
        summary=json.loads((path/'summary.json').read_text())
        if summary['status']!='passed' or summary['source_hash']!=record['source_hash']:
            raise ValueError('A400 checks are stale or failed')
        paths[name]=path
    if len({p.parent for p in paths.values()})!=1:raise ValueError('Mixed preparation runs')
    plan=json.loads((root/'a_de400_schedule.json').read_text())
    inv=load_inventory(paths['inventory'],record['source_hash'])
    if plan!=make_schedule(inv,rounds,config(rounds).seed) or js.digest(plan)!=record['schedule_hash']:
        raise ValueError('A400 schedule changed')
    expected=json.loads((root/'expected_experiment.json').read_text())
    if js.digest(expected)!=record['experiment_hash']:
        raise ValueError('Frozen experiment changed')
    if json.loads((paths['fixed']/'summary.json').read_text())['experiment_hash']!=record['experiment_hash']:
        raise ValueError('Fixed-forward check used different experimental inputs')
    return paths


def prepare(root,out,rounds,checks):
    root,out=Path(root).resolve(),Path(out).resolve();checks=Path(checks).resolve()
    source=js.source_fingerprint(root);cfg=config(rounds)
    if not checks.is_relative_to(root/'benchmarks/A_DE400_checks'):
        raise ValueError('Fresh A400 check directory required')
    tests=ET.parse(root/'logs/a_de400_related.xml').getroot()
    suites=list(tests) if tests.tag=='testsuites' else [tests]
    if not sum(int(s.get('tests',0)) for s in suites) or any(
        int(s.get(k,0)) for s in suites for k in ('failures','errors','skipped')):
        raise ValueError('A400 related regression failed or incomplete')
    inv=load_inventory(checks/'inventory',source);plan=make_schedule(inv,rounds,cfg.seed)
    old_plan=json.loads((root/'ac_shared_schedule.json').read_text())
    if plan['slots']!=old_plan['slots'][:rounds]:raise ValueError('Historical A structure schedule changed')
    js.immutable(root/'a_de400_schedule.json',plan)
    evaluator=ThreeSpinEvaluator(root,js.runtime_config(cfg),None);evaluator.load_forward()
    expected=json.loads((root/'expected_experiment.json').read_text())
    if js.digest(evaluator.contract)!=js.digest(expected):raise ValueError('Frozen experimental contract changed')
    # Cold-start outbound checks for every scheduled slot, without a provider
    # generation or physical search. No prior fitted winners are imported.
    sizes=[]
    for r in range(1,rounds+1):
        ctx=context_factory(plan)(cfg,r,inv,[],root/'offline_contexts',evaluator.contract)
        size=len(json.dumps(ctx,allow_nan=False,separators=(',',':')).encode())
        if size>cfg.context_bytes:raise ValueError('A400 cold-start context exceeds limit')
        sizes.append(size)
    record=dict(status='passed',protocol=VERSION,source_hash=source,config=cfg.model_dump(mode='json'),
        prepared_output=str(out),schedule_hash=js.digest(plan),experiment_hash=js.digest(expected),
        manifest_hash=js.digest(json.loads((root/'deployment_manifest.json').read_text())),
        artifact_paths={name:(checks/name).relative_to(root).as_posix() for name in ('inventory','poles','fixed')},
        cold_contexts_checked=rounds,largest_cold_context_bytes=max(sizes),
        provider_calls=0,search_parameter_attempts=0,historical_parameters_imported=False,
        inference_tier='approximate_recast',global_pvalue=None)
    check_record(root,out,rounds,record)
    js.immutable(root/'logs/a_de400_preparation.json',record)
    print(json.dumps(record,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--rounds',type=int,required=True);p.add_argument('--checks',type=Path)
    p.add_argument('--verify',action='store_true');a=p.parse_args()
    if a.verify:
        check_record(a.root,a.output,a.rounds,json.loads((a.root/'logs/a_de400_preparation.json').read_text()))
    elif a.checks is None:p.error('--checks is required for preparation')
    else:prepare(a.root,a.output,a.rounds,a.checks)
