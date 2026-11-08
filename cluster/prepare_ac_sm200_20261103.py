"""Bind verified cluster controls and their origin to authorized outputs and limits."""
import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from dm_discovery import EVALUATOR_VERSION
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
from cluster.ac_sm200_20261103 import VERSION,ROUNDS,config,protocol,guarded_context

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def offline_wire(root,base,inventory,experiment):
    from dm_discovery.agent_structure import mock_proposal,response_schema
    from dm_discovery.sm_competition import wrap,envelope_schema,unwrap
    from dm_discovery.joint_context import bounded_context
    from dm_discovery.joint_transport import encode_proposal
    from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
    from cluster.c_agent_transport import wire_schema as c_schema
    evidence=[]
    for arm in ('A','C'):
        cfg=config(arm)
        for r,kind in [(1,'dm_plus_background'),(1,'sm_process'),(ROUNDS,'dm_plus_background')]:
            ctx=guarded_context(root,base,arm)(cfg,r,inventory,[],base/'offline',experiment)
            if arm=='C':
                ctx=bounded_context(ctx,[],[],None,cfg,dict(provider_used=r-1,provider_limit=ROUNDS,points_used=0,points_limit=cfg.point_budget))
            amp=mock_proposal(ctx) if kind=='dm_plus_background' else None
            wire=named_base_from_vector(encode_proposal(amp)) if arm=='C' and amp is not None else amp
            raw=wrap(ctx,wire,kind=kind)
            if kind=='sm_process':raw['explanation']['process']=dict(channel='neutron_xe_elastic',energies_MeV=[8.,14.],weights=[.3,.7])
            sent=[]
            def transport(path,key,payload):
                sent.append(payload)
                from cluster.sm_sonnet_transport import encode
                native=envelope_schema(c_schema(ctx) if arm=='C' else response_schema())
                return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(encode(raw,native)))])
            reply=SonnetProvider('offline-placeholder',arm=arm,transport=transport,sm_wire=True,sm_json_prompt=True).propose(ctx,envelope_schema(response_schema()))
            if reply.get('format_error') or reply.get('provider_failure'):raise ValueError('Offline wire failed: '+str(reply))
            choice,decoded=unwrap(json.loads(reply['text']),ctx)
            if decoded!=amp:raise ValueError('Offline wire is not lossless')
            evidence.append(dict(arm=arm,round=r,kind=kind,wire_bytes=len(sent[0]['messages'][0]['content'].encode()),
                schema_bytes=len(json.dumps(json.loads(sent[0]['messages'][0]['content'])['response_json_schema'],separators=(',',':')).encode()),
                server_grammar_requested='format' in sent[0]['output_config'],
                mock_points=0 if amp is None else len(amp['points']),actual_provider_calls=0))
    return evidence


def verify(root,base):
    root,base=Path(root).resolve(),Path(base).resolve()
    r=json.loads((root/'logs/ac_sm200_preparation.json').read_text())
    if r['status']!='passed' or r['protocol']!=VERSION or r['base']!=str(base):raise ValueError('Preparation identity differs')
    if r['source_hash']!=js.source_fingerprint(root) or r['evaluator_version']!=EVALUATOR_VERSION:raise ValueError('Prepared source changed')
    if r['configs']!={a:config(a).model_dump(mode='json') for a in ('A','C')}:raise ValueError('Budget or policy changed')
    if r['protocols']!={a:protocol(root,a) for a in ('A','C')}:raise ValueError('Launcher changed')
    if r['outputs']!={a:str(base/f'run_{a}') for a in ('A','C')}:raise ValueError('Prepared output differs')
    if sha(root/'deployment_manifest.json')!=r['deployment_manifest_sha256']:raise ValueError('Manifest changed')
    for rel,h in r['evidence_sha256'].items():
        if sha(root/rel)!=h:raise ValueError('Preparation evidence changed: '+rel)
    checks=(root/r['checks']).resolve()
    if not checks.is_relative_to(root/'benchmarks/AC_SM200_checks'):raise ValueError('Invalid fresh check directory')
    v=json.loads((root/'logs/validation_summary.json').read_text())
    if (v['status']!='passed' or v['source_hash']!=r['source_hash'] or not v['source_unchanged']
            or not v['coverage_complete'] or v['failed'] or v['skipped'] or v['passed']!=v['tests']):
        raise ValueError('Complete successful validation required')
    return r


def prepare(root,base,checks):
    root,base,checks=map(lambda p:Path(p).resolve(),(root,base,checks))
    if not checks.is_relative_to(root/'benchmarks/AC_SM200_checks'):raise ValueError('Fresh checks required')
    source=js.source_fingerprint(root);files=['logs/validation_summary.json','logs/ac_sm200_related.xml',
        'expected_SM_experiment.json','expected_experiment.json']
    origin_path=root/'logs/physics_validation_origin.json'
    origin=json.loads(origin_path.read_text()) if origin_path.exists() else dict(mode='fresh_validation')
    if origin_path.exists():
        if (origin['source_hash']!=source or origin['evaluator_version']!=EVALUATOR_VERSION or
                origin['validation_summary_sha256']!=sha(root/'logs/validation_summary.json')):
            raise ValueError('Reused physics validation identity differs')
        files.append('logs/physics_validation_origin.json')
    suites=ET.parse(root/'logs/ac_sm200_related.xml').getroot()
    suites=list(suites) if suites.tag=='testsuites' else [suites]
    if sum(int(s.get('tests',0)) for s in suites)<18 or any(int(s.get(k,0)) for s in suites for k in ('errors','failures','skipped')):
        raise ValueError('Operational regression failed or incomplete')
    for name in ('matching','poles','fixed_forward','sm_profiles'):
        p=checks/name/'summary.json';r=json.loads(p.read_text())
        if r['status']!='passed' or r['source_hash']!=source:raise ValueError('Failed/stale '+name)
        files.append(p.relative_to(root).as_posix())
    from cluster.ac_sm200_validation_repair import NEW_SOURCE
    if source==NEW_SOURCE:
        p=checks/'fixed_forward/numerical_repair_comparison.json';comparison=json.loads(p.read_text())
        if comparison.get('status')!='passed' or comparison.get('source_hash')!=source:
            raise ValueError('Numerical repair requires unchanged reference comparison')
        files.append(p.relative_to(root).as_posix())
    evaluator=SMCompetitionEvaluator(root,js.runtime_config(config('A')),None)
    expected=json.loads((root/'expected_SM_experiment.json').read_text())
    if digest(evaluator.contract)!=digest(expected):raise ValueError('Frozen SM experiment differs')
    from dm_discovery.three_spin_policy import inventory as load_inventory
    inventory=load_inventory(checks/'matching',source)
    cold=offline_wire(root,base,inventory,expected)
    r=dict(status='passed',protocol=VERSION,source_hash=source,evaluator_version=EVALUATOR_VERSION,
        physics_validation_origin=origin,
        base=str(base),configs={a:config(a).model_dump(mode='json') for a in ('A','C')},
        protocols={a:protocol(root,a) for a in ('A','C')},outputs={a:str(base/f'run_{a}') for a in ('A','C')},
        checks=checks.relative_to(root).as_posix(),experiment_hash=digest(expected),
        dataset_hash=expected['dataset_hash'],deployment_manifest_sha256=sha(root/'deployment_manifest.json'),
        evidence_sha256={f:sha(root/f) for f in files},offline_wire_checks=cold,
        real_provider_calls=0,search_parameter_points=0,inference_tier='approximate_recast',global_pvalue=None)
    js.immutable(root/'logs/ac_sm200_preparation.json',r)
    verify(root,base)
    print(json.dumps(r,indent=2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','base'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--checks',type=Path);p.add_argument('--verify',action='store_true');a=p.parse_args()
    if a.verify:verify(a.root,a.base)
    elif a.checks is None:p.error('--checks required')
    else:prepare(a.root,a.base,a.checks)
