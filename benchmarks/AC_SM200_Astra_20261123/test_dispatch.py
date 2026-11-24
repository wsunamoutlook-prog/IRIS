"""Slurm handoff tests using temporary files and a synthetic scheduler."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest
import dispatch
from dm_discovery.schemas import digest


@pytest.fixture
def site(tmp_path,monkeypatch):
    campaign=tmp_path/'context_budget_campaign_Astra_20261123'
    parent=tmp_path/'context_budget_campaign_C250_20261117/run_C'
    prep=campaign/'maintenance/prepare'
    access=campaign/'maintenance/access_after_update_001'
    child=campaign/'run_C'
    def put(p,value):
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(value))
    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    live=dispatch.packed('run',{n:(dispatch.HERE/n).read_bytes() for n in dispatch.RUN_FILES})
    bridge=dispatch.packed('handoff',{'activate.py':dispatch.render(live).encode(),'handoff.sbatch':(dispatch.HERE/'handoff.sbatch').read_bytes()})
    bridge['run_files_sha256']=live['hashes']
    auth=json.loads((dispatch.HERE/'authorization.json').read_text())
    put(parent/'contract.json',{'synthetic':True})
    put(parent.parent/'submission.json',{'jobs':{'C':{'job_id':'9242720'}}})
    put(access/'submission.json',{'job_id':'201'})
    put(access/'model_access.json',dict(model='gpt-6.2-astra',status='passed_model_lookup',offline=False,generation_requests=0))
    put(prep/'submission.json',{'job_id':'202'})
    put(prep/'authorization.json',auth)
    put(prep/'manifest.json',live['hashes'])
    (prep/'tests.xml').write_text('<testsuites/>')
    put(prep/'regressions.json',dict(tests=165,skipped=0,failed=0,xml_sha256=sha(prep/'tests.xml')))
    scheduled=[]
    states={'9242720':'COMPLETED','201':'COMPLETED','202':'RUNNING'}
    def query(args,**kw):
        if args[0]=='sacct':
            j=args[args.index('-j')+1]
            return ''.join(j+k+'|'+states[j]+'|0:0\n' for k in ('','.batch'))
        if args[0]=='squeue':
            return ''.join(j+'|'+('AImplitude-C-SM200-prepare' if j=='202' else 'AImplitude-Astra-handoff')+'\n'
                           for j,state in states.items() if state=='RUNNING')
        if args[0]=='scontrol':
            return 'WorkDir='+str(campaign)
        raise AssertionError(args)
    def submit(args,**kw):
        assert args[0]=='sbatch'
        scheduled.append(args)
        return SimpleNamespace(returncode=0,stdout=str(300+len(scheduled))+'\n',stderr='')
    monkeypatch.setattr(subprocess,'check_output',query)
    monkeypatch.setattr(subprocess,'run',submit)
    monkeypatch.delenv('SLURM_JOB_ID',raising=False)
    def call(payload):
        code=dispatch.render(payload).replace("Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')",f'Path({str(tmp_path)!r})')
        code=code.replace('c6db21a88097a8f42c1878fed3656254d163716fba065e574dca3e45c08f60e8',sha(parent/'contract.json'))
        with redirect_stdout(io.StringIO()) as buf:
            try:exec(compile(code,'<test dispatcher>','exec'),{})
            except SystemExit as exc:assert exc.code in (0,None)
        return json.loads(buf.getvalue())
    def finish():
        states['202']='COMPLETED'
        put(child/'contract.json',{'synthetic_new':True})
        ctx=dict(next_round=232,verified_points=200000,explicit_rows=750,paid_requests=0)
        receipt=dict(status='prepared',authorization=auth,actual_context=ctx,child_contract_hash=digest({'synthetic_new':True}),new_paid_calls=0,new_physics_points=0)
        put(child/'astra_preparation.json',receipt)
        put(parent/'memory_continuation_claim.json',dict(target=str(child),receipt_hash=digest(receipt)))
    previous=os.umask(0o077)
    try:
        yield SimpleNamespace(**locals())
    finally:
        os.umask(previous)


def test_dependency_and_idempotent_launch(site):
    with pytest.raises(ValueError):site.call(site.live)
    bridge=site.call(site.bridge)
    assert not bridge['paid_search'] and '--dependency=afterok:202' in bridge['command']
    assert '--kill-on-invalid-dep=yes' in bridge['command']
    assert site.call(site.bridge)==bridge and len(site.scheduled)==1
    site.finish()
    site.states[bridge['job_id']]='RUNNING'
    with pytest.raises(ValueError,match='duplicate'):site.call(site.live)
    site.monkeypatch.setenv('SLURM_JOB_ID',bridge['job_id'])
    run=site.call(site.live)
    assert run['paid_search'] and run['jobs']['C']['job_id']=='302'
    assert site.call(site.live)==run and len(site.scheduled)==2


@pytest.mark.parametrize('bad',['bad_key','changed_proof','existing_request','unknown_submission'])
def test_failed_gate_submits_nothing(site,bad):
    site.finish()
    if bad=='bad_key':
        site.put(site.access/'model_access.json',{'status':'failed','generation_requests':0})
    if bad=='changed_proof':
        p=site.child/'astra_preparation.json'
        receipt=json.loads(p.read_text());receipt['actual_context']['next_round']=233
        site.put(p,receipt)
    if bad=='existing_request':
        site.put(site.child/'provider_transport/0232.request.json',{})
    if bad=='unknown_submission':
        site.put(site.campaign/'maintenance/run/submission_intent.json',{})
    with pytest.raises(ValueError):site.call(site.live)
    assert not site.scheduled
