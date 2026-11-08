"""Bounded real-shape feedback, independent of experimental fit quality."""
import copy
import json
from pathlib import Path

import pytest

from benchmarks import abc_bc_feedback_20261024 as fix
from dm_discovery.schemas import digest
from dm_discovery.joint_memory import compare_relationships
from dm_discovery.joint_policy import JointConfig, Relationship, joint_base_context
from dm_discovery.joint_search import MockProvider, MockEvaluator, mock_inventory, run

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT/'benchmarks/BC_feedback_recovery_20261024/fixtures'


def cfg(arm='C', **kw):
    return JointConfig(**(dict(arm=arm, rounds=8, population=8, generations=1,
        point_budget=1000, api_budget=100) | kw))


def fixture(arm):
    path = FIXTURES/f'{arm}_last_context.json'
    if not path.exists():
        pytest.skip('Optional real artifact; synthetic tests always run')
    return json.loads(path.read_text())


def synthetic_diag():
    """Same grid dimensions as production; all bins, including zero bins."""
    arrays = dict(observed=[0]*952, expected=[.123456]*952, nll=[.123456]*952,
        residual=[-.351364]*952, delta_q=[1.23456e-10]*952, included=[True]*952)
    return dict(samples=[dict(name=name, shape=[17,56], **copy.deepcopy(arrays))
                for name in ('science','prompt','delayed')], global_pvalue=None,
                precision=dict(significant_digits=6), inference_tier='synthetic_test')


def history_fixture(n=120, dense=False):
    inv=mock_inventory(); history=[]; points=[]
    for r in range(1,n+1):
        selected=[dict(tensor_id=(inv[i]['id'] if i<len(inv) else 'c_'+f'{i:064x}'),
            degree=1,proton0=1.,neutron0=-.5,proton1=.01,neutron1=-.02)
            for i in range(48 if dense else 1)]
        current=[]
        for i in range(5):
            status = ['scored','scored','unsupported_physics','numerical_unresolved','physical_rejection'][i]
            category = {2:'capability_gap',3:'numerical_unresolved',4:'physical_rejection'}.get(i)
            p=dict(id=f'r{r:04d}_p{i:04d}', label=f'a{i}', round=r, structure_id='s'+str(r),
                origin='agent', branch=('elastic','endo','exo')[(r-1)%3],
                parameters=dict(mass_GeV=10.+r, splitting_coordinate=.2,
                                selected=copy.deepcopy(selected)),
                delta_keV=100., status=status, q=float(i+r/100) if i<2 else None,
                reward=float(i+r/100-.2) if i<2 else None,
                result=dict(failure=None if i<2 else dict(category=category,code=status,
                    witness=dict(long='x'*10000)), failure_class=category,
                    fit_feedback_summary=dict(q=1.,q_bins=2.,q_aux=-1.,largest_gains=['x'*10000])))
            if i == 1:
                p['parameters']['selected'][0]['proton0'] = 1.1
            current.append(p)
        relation = compare_relationships([Relationship(hypothesis='One local probe',
            left='batch:a1',right='batch:a0',metric='q',expected='greater')],current,[])
        row=dict(round=r,branch=current[0]['branch'],structure_id='s'+str(r),
            selected=selected, points_ref=dict(path=f'points/{r:04d}.json',hash=digest(current)),
            relationships=relation, best_q={'q':current[1]['q']},best={'reward':current[1]['reward']},
            outcome_counts={p['status']:1 for p in current}, validation_error=None,
            policy={},weights={})
        history.append(row); points.extend(current)
    return history,points


@pytest.mark.parametrize('arm',['B','C'])
@pytest.mark.parametrize('dense',[False,True])
def test_120_round_maps_and_dense_parameters_are_bounded(tmp_path,arm,dense):
    c=cfg(arm); history,points=history_fixture(dense=dense)
    base=joint_base_context(c,121,mock_inventory(),history,tmp_path,{})
    diag=synthetic_diag(); before=digest([base,history,points,diag])
    result=fix.bounded_context(base,history,points,diag,c)
    assert digest([base,history,points,diag])==before
    assert result['fit_diagnostics']==diag
    assert len(fix.encoded(result))<284000
    assert result['coverage']['completed_rounds']==120
    assert result['coverage']['evaluated_points']==600
    assert result['memory_selection']['omitted_points']>0
    assert result['policy']==base['policy'] and result['grammar']==base['grammar']
    assert result['optimizer']==base['optimizer'] and result['contract']==base['contract']
    assert not any('fit_feedback_summary' in p for p in result['parameter_memory'])
    statuses={p['status'] for p in result['parameter_memory']}
    assert {'unsupported_physics','numerical_unresolved','physical_rejection'}<=statuses
    assert all(p['q'] is None and p['reward'] is None for p in result['parameter_memory'] if p['status']!='scored')
    ids={p['id'] for p in result['parameter_memory']}
    for rel in result['relationship_memory']:
        assert set(rel['evidence'])<=ids
    assert result['relationship_memory']
    again=fix.bounded_context(base,history,points,diag,c)
    assert fix.encoded(result)==fix.encoded(again)


@pytest.mark.parametrize('arm',['B','C'])
def test_real_complete_bin_maps_and_lean_historical_points(tmp_path,arm):
    old=fixture(arm);c=cfg(arm)
    history,points=history_fixture(120)
    base=joint_base_context(c,121,mock_inventory(),history,tmp_path,old['contract'])
    result=fix.bounded_context(base,history,points,old['fit_diagnostics'],c)
    assert result['fit_diagnostics']==old['fit_diagnostics']
    assert len(result['fit_diagnostics']['samples'])==5
    assert len(fix.encoded(result))<260000
    for p in result['parameter_memory']:
        original=next(x for x in points if x['id']==p['id'])
        assert p['parameters']==original['parameters']
        assert p['provenance']['point_hash']==digest(original)
    assert result['memory_selection']['diagnostic_hash']==digest(old['fit_diagnostics'])


def test_no_silent_bin_removal_when_mandatory_content_cannot_fit(tmp_path):
    c=cfg();base=joint_base_context(c,1,mock_inventory(),[],tmp_path,{})
    diag=dict(samples=[dict(name='oversized_fixture',observed=list(range(100000)))])
    before=digest(diag)
    with pytest.raises(ValueError,match='No bins were discarded'):
        fix.bounded_context(base,[],[],diag,c)
    assert digest(diag)==before


def test_corrupted_relationship_is_rejected(tmp_path):
    c=cfg();h,points=history_fixture(1);h[0]['relationships'][0]['evidence_hashes'][0]='bad'
    base=joint_base_context(c,2,mock_inventory(),h,tmp_path,{})
    with pytest.raises(ValueError,match='Changed relationship'):
        fix.bounded_context(base,h,points,None,c)


@pytest.mark.parametrize('arm',['B','C'])
def test_fresh_and_checkpointed_mock_have_identical_work(tmp_path,arm):
    c=cfg(arm)
    with fix.context_adapter():
        first=run(ROOT,c,tmp_path/'split',pause_after_round=True)
        assert first['rounds_completed']==1
        old=(tmp_path/'split/rounds/0001.json').read_bytes()
        done=run(ROOT,c,tmp_path/'split',resume=True)
        whole=run(ROOT,c,tmp_path/'whole')
        journal=(tmp_path/'split/work.jsonl').read_bytes()
        replay=run(ROOT,c,tmp_path/'split',resume=True)
    assert (tmp_path/'split/work.jsonl').read_bytes()==journal
    assert (tmp_path/'split/rounds/0001.json').read_bytes()==old
    assert done['rounds_completed']==whole['rounds_completed']==8
    for key in ('mock_calls','de_point_evaluations','direct_point_evaluations','best_q','best_reward'):
        assert done[key]==whole[key]==replay[key]
    assert done['unresolved_work']==0
    for r in range(1,9):
        a=json.loads((tmp_path/f'split/points/{r:04d}.json').read_text())
        b=json.loads((tmp_path/f'whole/points/{r:04d}.json').read_text())
        assert a==b


def test_A_not_changed_and_all_other_node_specs_retained(tmp_path,monkeypatch):
    import dm_discovery.joint_search as core
    original=core.build_graph; captures=[]
    def capture(*args,**kwargs):
        g=original(*args,**kwargs);captures.append((g,dict(g.nodes),set(g.edges),dict(g.branches)))
        return g
    monkeypatch.setattr(core,'build_graph',capture)
    for arm in ('A','B','C'):
        c=cfg(arm);out=tmp_path/arm;out.mkdir()
        runtime=core.runtime_config(c);ledger=core.JointLedger(out,runtime)
        evaluator=MockEvaluator(ROOT,runtime,ledger)
        with fix.context_adapter():
            g=core.build_graph(ROOT,c,out,mock_inventory(),ledger,evaluator,MockProvider())
        _,old,edges,branches=captures[-1]
        assert g.edges==edges and g.branches==branches
        assert all(g.nodes[name] is node for name,node in old.items() if name!='context' or arm=='A')
        if arm!='A':assert g.nodes['context'] is not old['context']
    assert core.build_graph is capture


@pytest.mark.parametrize('arm',['B','C'])
def test_failed_context_checkpoint_can_resume_without_reissue(tmp_path,monkeypatch,arm):
    c=cfg(arm,rounds=5);out=tmp_path/arm
    original=fix.make_context
    def fail(*args,**kwargs):
        state=args[6]
        if state['round']==3:raise ValueError('fixture context overflow')
        return original(*args,**kwargs)
    monkeypatch.setattr(fix,'make_context',fail)
    with fix.context_adapter(),pytest.raises(ValueError,match='fixture context'):
        run(ROOT,c,out)
    before=(out/'work.jsonl').read_bytes()
    old_rows={p.name:p.read_bytes() for p in (out/'rounds').glob('*.json')}
    assert len(old_rows)==2
    monkeypatch.setattr(fix,'make_context',original)
    with fix.context_adapter():done=run(ROOT,c,out,resume=True)
    assert (out/'work.jsonl').read_bytes().startswith(before)
    assert all((out/'rounds'/p).read_bytes()==raw for p,raw in old_rows.items())
    assert done['mock_calls']==5 and done['rounds_completed']==5
    assert done['de_point_evaluations']+done['direct_point_evaluations']==5*c.points_per_round


def test_C_adapter_still_cannot_call_DE(tmp_path,monkeypatch):
    import dm_discovery.joint_search as core
    monkeypatch.setattr(core,'optimize',lambda *a,**k:pytest.fail('C called DE'))
    with fix.context_adapter():result=run(ROOT,cfg(rounds=3),tmp_path/'c')
    assert result['rounds_completed']==3 and result['de_point_evaluations']==0
