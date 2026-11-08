"""Offline A400 controls; no real provider, experimental score or paid scan."""
import json
from pathlib import Path

import pytest

from cluster.a_de400_20261030 import config,context_factory,run,VERSION
from cluster.ac_shared_schedule import make_schedule
from cluster.ac_sonnet_runner_20261028 import config as old_config
from cluster.test_ac100_sol61 import FixedMock
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.three_spin_policy import catalog

ROOT=Path(__file__).resolve().parents[1]


def schedule(tmp_path,rounds):
    cfg=config(rounds);plan=make_schedule(catalog(),rounds,cfg.seed)
    path=tmp_path/'schedule.json';path.write_text(json.dumps(plan))
    return path,plan


def test_de400_budget_fixed_schedule_and_old_configs_preserved(tmp_path):
    cfg=config(100)
    assert (cfg.population,cfg.generations,cfg.points_per_round,cfg.point_budget,cfg.api_budget)==(25,15,400,40000,100)
    assert cfg.workers==8 and cfg.search_metric=='q' and cfg.complete_allocation
    assert config(25).point_budget==10000
    assert (old_config('A').points_per_round,old_config('C').points_per_round)==(100,1000)
    _,plan=schedule(tmp_path,100)
    assert plan==make_schedule(catalog(),100,old_config('A').seed)
    assert sum(s['structural_exploration_slot'] for s in plan['slots'])==25
    ctx=context_factory(plan)(cfg,1,catalog(),[],tmp_path,{})
    assert ctx['optimizer']['agent_batch']==1 and ctx['optimizer']['points_per_round']==400
    assert ctx['memory_hash']==digest([]) and ctx['allocation_protocol']['adaptive'] is False
    assert ctx['de_allocation']['maximum_generations']==15
    assert ctx['de_allocation']['historical_fitted_parameters_imported'] is False
    assert ctx['matched_schedule']['fixed_slot']==plan['slots'][0]


def test_de400_all_spins_serial_parallel_same_trajectory_and_saved_resume(tmp_path):
    path,_=schedule(tmp_path,3);outputs=[]
    for workers in (1,2):
        out=tmp_path/f'w{workers}'
        kwargs=dict(rounds=3,workers=workers,provider=FixedMock())
        first=run(ROOT,out,None,None,path,pause_after_round=True,**kwargs)
        assert first['status']=='paused' and first['point_evaluations']==400
        journal=(out/'work.jsonl').read_bytes()
        result=run(ROOT,out,None,None,path,resume=True,**kwargs)
        assert result['status']=='completed' and result['point_evaluations']==1200
        assert result['mock_calls']==3 and result['api_calls_reserved']==0
        assert result['inference_tier']=='synthetic_test' and result['global_pvalue'] is None
        assert (out/'work.jsonl').read_bytes().startswith(journal)
        assert result['contract']['protocol']['version']==VERSION
        points=[json.loads((out/f'points/{r:04d}.json').read_text()) for r in (1,2,3)]
        for rows in points:
            assert len(rows)==400
            assert [r['origin'] for r in rows[:25]]==['agent']+['broad']*24
            assert all(r['origin']=='de' for r in rows[25:])
        outputs.append(points)
        journal=(out/'work.jsonl').read_bytes()
        assert run(ROOT,out,None,None,path,resume=True,**kwargs)['reserved_work']==result['reserved_work']
        assert (out/'work.jsonl').read_bytes()==journal
    assert outputs[0]==outputs[1]


def test_de400_extends_same_initial_a100_trajectory_without_champion_import(tmp_path):
    from cluster.ac_sonnet_runner_20261028 import run as old_run
    path,_=schedule(tmp_path,1)
    old_run(ROOT,tmp_path/'a100','A',None,None,path,physical=False,
        provider=FixedMock(),rounds=1,workers=1)
    run(ROOT,tmp_path/'a400',None,None,path,rounds=1,workers=1,provider=FixedMock())
    short=json.loads((tmp_path/'a100/points/0001.json').read_text())
    long=json.loads((tmp_path/'a400/points/0001.json').read_text())
    assert short==long[:100] and len(long)==400
    assert max(p['q'] for p in long if p['status']=='scored')>=max(p['q'] for p in short if p['status']=='scored')
    ctx=json.loads((tmp_path/'a400/contexts/0001.json').read_text())
    assert ctx['memory_hash']==digest([])


class ValidFlat(js.MockEvaluator):
    def evaluate(self,item,card):
        return self.ledger.perform('physics',dict(card=card.identity),lambda:dict(
            status='scored',q=-2.,reward=-3.,card=card.model_dump(mode='json')))['value']


def test_de400_genuine_early_convergence_fill_is_labelled_and_budgeted(tmp_path):
    path,plan=schedule(tmp_path,1);cfg=config(1,workers=1)
    out=tmp_path/'flat'
    result=js.run(ROOT,cfg,out,provider=FixedMock(),evaluator_factory=ValidFlat,
        context_factory=context_factory(plan),protocol={'test':'flat scored control'})
    assert result['point_evaluations']==400 and result['mock_calls']==1
    row=json.loads((out/'rounds/0001.json').read_text())
    assert row['DE_converged'] is True and row['optimizer_status']=='population_tolerance'
    assert row['optimizer_point_attempts']==50 and row['budget_fill_point_attempts']==350
    points=json.loads((out/'points/0001.json').read_text())
    assert sum(p['origin']=='budget_fill' for p in points)==350
    assert row['best']['q']==-2. and row['best']['reward']==-3.


def test_de400_rejects_schedule_and_resume_budget_mutation(tmp_path):
    path,plan=schedule(tmp_path,1)
    out=tmp_path/'original';kwargs=dict(rounds=1,workers=1,provider=FixedMock())
    run(ROOT,out,None,None,path,**kwargs)
    journal=(out/'work.jsonl').read_bytes()
    plan['slots'][0]['branch']='exo';path.write_text(json.dumps(plan))
    with pytest.raises(ValueError,match='schedule'):
        run(ROOT,out,None,None,path,resume=True,**kwargs)
    path,_=schedule(tmp_path,2)
    with pytest.raises((RuntimeError,ValueError),match='[Ii]mmutable|overwrite'):
        run(ROOT,out,None,None,path,rounds=2,workers=1,provider=FixedMock(),resume=True)
    assert (out/'work.jsonl').read_bytes()==journal


def test_preparation_rejects_other_output_budget_and_stale_source_before_launch(tmp_path):
    from cluster.prepare_a_de400_20261030 import check_record
    root=tmp_path/'project';root.mkdir();out=tmp_path/'run'
    record=dict(status='passed',protocol=VERSION,prepared_output=str(out.resolve()),
        config=config(100).model_dump(mode='json'),source_hash=js.source_fingerprint(root))
    for change in (dict(prepared_output=str(tmp_path/'old_C')),
                   dict(config=config(25).model_dump(mode='json')),
                   dict(source_hash='0'*64),dict(status='running')):
        with pytest.raises(ValueError,match='source/output/budget mismatch'):
            check_record(root,out,100,dict(record,**change))
    # Even a correct-looking record cannot substitute for full validation.
    (root/'logs').mkdir()
    (root/'logs/validation_summary.json').write_text(json.dumps(dict(status='running',source_hash=record['source_hash'])))
    with pytest.raises(ValueError,match='full validation'):
        check_record(root,out,100,record)


def test_slurm_only_starts_after_checks_and_uses_explicit_400_configuration():
    import subprocess
    from unittest.mock import patch
    import cluster.stage_a_de400_20261030 as stage
    # Existing paths block before job submission; guard is independent of SSH.
    with patch.object(Path,'exists',return_value=True),patch.object(stage.subprocess,'run') as submit:
        with pytest.raises(SystemExit,match='already exists'):stage.main()
        submit.assert_not_called()
    for name in ('a_de400_prepare_20261030.sbatch','a_de400_run_20261030.sbatch'):
        subprocess.run(['bash','-n',str(ROOT/'cluster'/name)],check=True)


@pytest.mark.parametrize('fail_search_submission',[False,True])
def test_submission_receipt_preserves_gate_and_prevents_duplicate_jobs(tmp_path,monkeypatch,fail_search_submission):
    import hashlib,sys,tarfile
    from types import SimpleNamespace
    import cluster.stage_a_de400_20261030 as stage
    monkeypatch.setattr(stage,'BASE',tmp_path)
    monkeypatch.setattr(sys,'path',list(sys.path))
    old=tmp_path/'project_context1';(old/'src').mkdir(parents=True)
    (old/'src/fixture.py').write_text('synthetic_deployment_fixture=True\n')
    (old/'.venv-cluster').mkdir()
    source=js.source_fingerprint(old)
    manifest=dict(source_hash=source,files={'src/fixture.py':hashlib.sha256((old/'src/fixture.py').read_bytes()).hexdigest()})
    (old/'deployment_manifest.json').write_text(json.dumps(manifest))
    (tmp_path/'a_de400_patch_20261030.json').write_text('{}')
    with tarfile.open(tmp_path/'a_de400_20261030.tar.gz','w:gz'):pass
    # Synthetic gate input exercises staging transactions only; no real
    # scientific validation is claimed and no subprocess is actually started.
    (tmp_path/'a_de400_local_gate_20261030.json').write_text(json.dumps(dict(status='passed',
        full_validation={'status':'passed','source_hash':source},source_hash=source,
        parent_source_hash=source,authorized_rounds=100,authorized_points=40000)))
    calls=[]
    def fake_process(args,**kwargs):
        calls.append(args)
        if args[0]=='squeue':return SimpleNamespace(stdout='')
        if '--dependency=afterok:12345' in args:
            if fail_search_submission:raise RuntimeError('Synthetic submission failure')
            return SimpleNamespace(stdout='12346\n')
        assert args[0]=='sbatch'
        return SimpleNamespace(stdout='12345\n')
    monkeypatch.setattr(stage.subprocess,'run',fake_process)
    if fail_search_submission:
        with pytest.raises(RuntimeError,match='Synthetic submission failure'):stage.main()
    else:stage.main()
    record=json.loads((tmp_path/'a_de400_submission_20261030.json').read_text())
    assert record['preparation_job']=='12345'
    assert record['search_job']==(None if fail_search_submission else '12346')
    assert record['total_point_cap']==40000 and record['total_proposal_cap']==100
    assert record['automatic_monitoring'] is False and record['C_modified'] is False
    assert '--dependency=afterok:12345' in calls[-1] and '--kill-on-invalid-dep=yes' in calls[-1]
    count=len(calls)
    with pytest.raises(SystemExit,match='already exists'):stage.main()
    assert len(calls)==count
