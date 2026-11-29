from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import json
import multiprocessing
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

import budget461 as b
import control461 as ctl
import extension as ext
from dm_discovery import joint_search as js, parallel_de
from dm_discovery.amplitude_agent import BudgetExceeded, IncompleteWork
from dm_discovery.schemas import digest


def old_cfg():
    return b.parent.PhaseConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        sm_competition=True,detector_response='eft2024_moments',structure_policy='agent_structure_c_v1',
        seed=2026102802,rounds=311,api_budget=311,point_budget=271003,batch_size=1000,workers=8)


def terminal(points=260010):
    return dict(status='completed',stop_reason='requested_rounds',rounds_completed=311,api_calls_reserved=311,
                unresolved_work=0,error=None,next_nodes=[],point_evaluations=points,
                reserved_work=dict(point=points,de=0,provider=311,physics=245000,profile=252000))


@pytest.mark.parametrize('points',[221003,221004,250000,271002,271003])
def test_exact_remaining_budget_and_unchanged_scientific_fields(points):
    old=old_cfg()
    cfg=b.from_terminal(old.model_dump(),points)
    assert b.LAST-261==200 and b.LAST-(b.FIRST-1)==150
    assert cfg.model_dump()==dict(old.model_dump(),rounds=461,api_budget=461,point_budget=points+150000)
    assert cfg.point_budget<=421003
    with b.scope():
        r=js.runtime_config(cfg,True)
        assert r.model_dump()==dict(js.runtime_config(old,True).model_dump(),max_rounds=461,
                                   max_physics_calls=cfg.point_budget,max_de_calls=cfg.point_budget)
        assert type(js.runtime_config(old,True)) is b.parent.PhaseRuntime
    assert js.runtime_config is b.parent._original_runtime
    with pytest.raises(ValidationError):b.parent.PhaseConfig.model_validate(cfg.model_dump())
    with pytest.raises(ValidationError):b.UnifiedConfig.model_validate_json(r.model_dump_json())


@pytest.mark.parametrize('points',[True,221002,271004,270000.0])
def test_no_budget_refunds_or_new_points_outside_c311(points):
    with pytest.raises(ValueError):b.point_limit(points)


@pytest.mark.parametrize('key,value',[('arm','A'),('rounds',462),('api_budget',462),('point_budget',421004),('workers',4)])
def test_no_extension_for_other_arm_or_changed_limits(key,value):
    cfg=b.from_terminal(old_cfg().model_dump(),271003)
    with pytest.raises(ValueError):b.Search.model_validate(dict(cfg.model_dump(),**{key:value}))


class Worker:
    def __init__(self,_root,cfg,_ledger):
        self.contract={'seed':cfg.seed,'detector':cfg.detector_response}
        self.config=cfg


def worker_contract():
    r=parallel_de._worker_evaluator.config
    return r.max_de_calls,r.max_physics_calls,r.max_rounds,r.de_workers


def test_fresh_worker_validates_actual_coordinator_cap(tmp_path):
    r=b.runtime(b.from_terminal(old_cfg().model_dump(),245679),True)
    contract=digest(Worker(tmp_path,r,None).contract)
    with b.scope(), ProcessPoolExecutor(max_workers=1,mp_context=multiprocessing.get_context('spawn'),
            initializer=parallel_de.worker_init,initargs=(str(tmp_path),r.model_dump_json(),Worker,contract,None,None)) as pool:
        assert pool.submit(worker_contract).result(timeout=90)==(395679,395679,461,8)
    with pytest.raises(ValidationError):b.Runtime.model_validate(dict(r.model_dump(),max_physics_calls=421003))


@pytest.mark.parametrize('kind',['provider','point','de','physics'])
def test_durable_final_reservation_blocks_duplicate_and_one_extra(tmp_path,kind):
    r=b.runtime(b.from_terminal(old_cfg().model_dump(),260010),True)
    ledger=js.JointLedger(tmp_path,r)
    limit=461 if kind=='provider' else 410010
    ledger._counts[kind]=limit-1
    assert ledger.reserve(kind,{'slot':'last'}) is None
    with pytest.raises(IncompleteWork):ledger.reserve(kind,{'slot':'last'})
    with pytest.raises(BudgetExceeded):ledger.reserve(kind,{'slot':'beyond'})
    assert ledger._counts[kind]==limit


@pytest.mark.parametrize('change',[{'rounds_completed':310},{'stop_reason':'point_budget'},{'status':'blocked'},
    {'error':{'outcome_unknown':True}},{'unresolved_work':1},{'next_nodes':['propose']},{'api_calls_reserved':312},
    {'point_evaluations':230010}])
def test_terminal_requires_clean_c311_and_matching_counts(change):
    original=terminal()
    assert ext.terminal_totals(original)==original['reserved_work']
    with pytest.raises(ValueError):ext.terminal_totals(dict(original,**change))


def test_durable_sqlite_moves_from_closed_311_to_next_context_without_work(tmp_path):
    old=old_cfg()
    cfg=b.from_terminal(old.model_dump(),260010)
    history=[dict(round=i,example=i%3) for i in range(1,312)]
    counts=dict(point=260010,de=0,provider=311)
    ledger=SimpleNamespace(_counts=counts)
    archive=tmp_path/'lineage'
    archive.mkdir()
    opts={'configurable':{'thread_id':'joint_C'}}
    def graph(config,conn):
        return js.build_graph(tmp_path,config,tmp_path,[],ledger,None,None).compile(checkpointer=js.SqliteSaver(
              conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[])))
    with b.scope(),closing(sqlite3.connect(archive/'checkpoints.sqlite',check_same_thread=False)) as conn:
        app=graph(old,conn)
        app.update_state(opts,dict(round=311,memory=history,provider_failure={},error=''),as_node='remember')
        assert not app.get_state(opts).next
    original=ctl.sha(archive/'checkpoints.sqlite')
    with b.scope():
        ext.warm.advance_checkpoint(tmp_path,tmp_path,cfg,ledger,history)
        with closing(sqlite3.connect(tmp_path/'checkpoints.sqlite',check_same_thread=False)) as conn:
            state=graph(cfg,conn).get_state(opts)
            assert state.next==('context',) and state.values['round']==312 and state.values['memory']==history
    assert ctl.sha(archive/'checkpoints.sqlite')==original and not (tmp_path/'work.jsonl').exists()


def test_live_gate_matches_offline_proof_before_first_request(tmp_path,monkeypatch):
    monkeypatch.setattr(ctl,'STAGE',tmp_path)
    ctx={'round':312};history=[{'round':i} for i in range(1,312)]
    used=dict(points_used=260010,points_limit=410010,provider_used=311,provider_limit=461)
    proof=dict(context_hash=digest(ctx),history_hash=digest(history),budget=used,verified_point_memory_rows=4)
    with pytest.raises(ValueError):ext.live_gate(dict(ctx,wrong=True),history,[1,2,3,4],used,proof)
    assert not list(tmp_path.iterdir())
    ext.live_gate(ctx,history,[1,2,3,4],used,proof)
    assert ctl.load(tmp_path/'verified_live_C312_input.json')==proof
    with pytest.raises(FileExistsError):ext.live_gate(ctx,history,[1,2,3,4],used,proof)
    with pytest.raises(ValueError):ext.live_gate({'round':462},[{}]*461,[],dict(used,provider_used=461),proof)


def test_data_dependent_first_input_must_bind_the_previous_journal():
    h=[dict(round=i) for i in range(1,312)]
    rows=[dict(hash=str(n),kind='provider',event=('reserved' if n%2==0 else 'completed')) for n in range(522)]
    ledger=SimpleNamespace(rows=rows)
    p=dict(terminal_counts={'provider':261},journal_tail='521',actual_C262={'history_hash':digest(h[:261])})
    ext.check_prefix(ledger,p,h)
    with pytest.raises(ValueError):ext.check_prefix(ledger,dict(p,journal_tail='failed'),h)
    with pytest.raises(ValueError):ext.check_prefix(ledger,p,[{'round':0}]+h[1:])


def test_future_and_stop_evidence_are_preserved(tmp_path):
    out=tmp_path/'run_C';(out/'provider_transport').mkdir(parents=True)
    request=out/'provider_transport/0312.request.json';request.write_text('keep')
    with pytest.raises(ValueError):ext.check_no_next_artifacts(out)
    marker=out/'boundary_pause.json';marker.write_text('keep')
    with pytest.raises(ValueError):ext.check_markers(out)
    assert request.read_text()==marker.read_text()=='keep'


def test_dependencies_cover_each_active_owner_and_verify_completed_batch():
    good=lambda j:[j+'|COMPLETED|0:0',j+'.batch|COMPLETED|0:0']
    assert ctl.after_success(['101','102'],{'101':'search','102':'verify'},good)==['101','102']
    assert ctl.after_success(['101','102'],{'101':'search'},good)==['101']
    with pytest.raises(ValueError):ctl.after_success(['101'],{},lambda j:[j+'|COMPLETED|0:0'])
    with pytest.raises(ValueError):ctl.after_success(['101'],{},lambda j:[j+'.batch|FAILED|75:0'])


def test_pending_preparation_has_no_search_or_parent_directory_write():
    args=ctl.submission_command('prepare',['101','102'])
    assert '--dependency=afterok:101:102' in args and '--kill-on-invalid-dep=yes' in args
    assert args[-1]=='prepare' and '--job-name=AImplitude-Astra-C461-prepare' in args
    assert not any(str(ctl.PARENT.parent) in a for a in args)
    paid=ctl.submission_command('live',['103'])
    assert '--dependency=afterok:103' in paid and '--signal=B:USR1@3600' in paid
    assert '--cpus-per-task=8' in paid and '--mem=128G' in paid and '--time=7-00:00:00' in paid


def test_one_submission_per_role_and_uncertain_scheduler_response(tmp_path,monkeypatch):
    stage=tmp_path/'stage';stage.mkdir()
    monkeypatch.setattr(ctl,'STAGE',stage);monkeypatch.setattr(ctl,'CAMPAIGN',tmp_path)
    (stage/'manifest.json').write_text('{}')
    calls=[]
    def slurm(*args):
        calls.append(args)
        return '103' if len(calls)==1 else 'ambiguous'
    monkeypatch.setattr(ctl,'query',slurm)
    monkeypatch.setattr(ctl.subprocess,'run',lambda *a,**kw:SimpleNamespace(returncode=0))
    first=ctl.submit('prepare',['101','102'])
    assert ctl.submit('prepare',['101','102'])==first and len(calls)==1
    with pytest.raises(ValueError):ctl.submit('verify',[])
    with pytest.raises(FileExistsError):ctl.submit('verify',[])
    assert len(calls)==2 and not (stage/'verify_submission.json').exists()


def test_authorization_counts_original_fifty_inside_two_hundred():
    f=Path(__file__).with_name('authorization.json');a=ctl.load(f)
    assert ctl.sha(f)==ctl.AUTH_SHA and a['model']==ext.warm.MODEL
    assert a['first_round']==262 and a['next_round']==b.FIRST and a['last_round']==b.LAST
    assert a['total_new_proposals']==b.LAST-261==200
    assert a['additional_after_C311']==150 and a['cumulative_point_cap']==b.CAP==421003
    assert a['point_cap_after_C261']==200000 and (a['explicit_dm_points'],a['exploration_dm_points'])==(750,250)
