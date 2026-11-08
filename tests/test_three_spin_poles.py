"""Registered pole integration, finite physical controls and budgeted graph tests."""
import copy,json
from pathlib import Path
from collections import Counter
import numpy as np
import pytest
from dm_discovery.joint_policy import JointConfig,validate_proposal,structure_id
from dm_discovery.three_spin_policy import catalog,base_context,materialize_point,proposal_class
from dm_discovery.three_spin_poles import PolePoint,contract,require_registered
from dm_discovery.joint_search import run,MockProvider
from dm_discovery.joint_transport import encode_proposal,decode_wire
from dm_discovery.joint_memory import parameters,combination_comparison,flattened
from dm_discovery.response_capability import MissingNuclearResponse
from benchmarks.three_spin_pole_checks_20261027 import control,born,equivalent_contact
from dm_discovery.f_matching import point_qv
from dm_discovery.f_transitions import transition_qv
ROOT=Path(__file__).resolve().parents[1]


def cfg(arm='C',**kw):
    data=dict(arm=arm,theory_scope='three_spin_contact',pole_search=True,rounds=27,api_budget=27,
        point_budget=540,batch_size=8,population=8,generations=0,complete_allocation=True)
    data.update(kw);return JointConfig(**data)


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('delta',[0.,100.,-100.])
@pytest.mark.parametrize('kind',['P','CP'])
def test_independent_full_spin_born(family,delta,kind):
    item,p=control(family,kind,mediator=.1,delta=delta,count=2);card=item.card()
    point=transition_qv(1000.,.17,.0013,delta*1e-6) if delta else point_qv(1000.,.17,.0013)
    for n in ('proton','neutron'):
        np.testing.assert_allclose(card.matrix(point,n),born(point,p,family,n),rtol=2e-10,atol=1e-18)
    recorded=parameters(card,p.model_dump(mode='json')['selected'],'a0')
    for a,b in zip(recorded['poles'],p.model_dump(mode='json')['poles']):
        assert a['id']==b['id']
        np.testing.assert_allclose([a[k] for k in a if k!='id'],[b[k] for k in a if k!='id'],rtol=1e-15)
    x,bounds=item.optimizer_coordinates();changed=np.array(x);changed[-1]*=.5
    assert parameters(item.at(changed),recorded['selected'],'a0')['poles']!=recorded['poles']


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
def test_heavy_contact_limit_and_propagator_not_polynomial(family):
    item,p=control(family,mediator=1000.);card=item.card();point=point_qv(1000.,.2,.001)
    heavy=equivalent_contact(card,0.,family)
    for n in ('proton','neutron'):
        exact=card.matrix(point,n);local=heavy.matrix(point,n)
        error=np.linalg.norm(exact-local)/np.linalg.norm(exact)
        assert np.isclose(error,abs(point.t)/1e6,rtol=2e-7,atol=1e-15)
    # Physical simple pole has a factorized 2x2 residue, not arbitrary residues.
    e=p.poles[0]
    R=np.outer([e.dark_s,e.dark_p],[e.proton_s,e.proton_p])
    assert abs(np.linalg.det(R))<1e-15


@pytest.mark.parametrize('arm',['A','B','C','D'])
def test_all_arms_cover_classes_and_replay(tmp_path,arm):
    c=cfg(arm);first=run(ROOT,c,tmp_path/arm,pause_after_round=True)
    final=run(ROOT,c,tmp_path/arm,resume=True)
    assert first['status']=='paused' and final['status']=='completed'
    memory=[json.loads(p.read_text()) for p in sorted((tmp_path/arm/'rounds').glob('*.json'))]
    assert not any(r['validation_error'] for r in memory)
    assert Counter((r['family'],r['branch'],r['interaction_class']) for r in memory)=={
        (f,b,k):1 for f in ('scalar','fermion','vector') for b in ('elastic','endo','exo') for k in ('C','P','CP')}
    journal=(tmp_path/arm/'work.jsonl').read_bytes();run(ROOT,c,tmp_path/arm,resume=True)
    assert journal==(tmp_path/arm/'work.jsonl').read_bytes()
    assert final['api_calls_reserved']==0
    assert final['inference_tier']=='synthetic_test'
    with pytest.raises(RuntimeError,match='Immutable artifact mismatch'):
        run(ROOT,c.model_copy(update={'pole_search':False}),tmp_path/arm,resume=True)


@pytest.mark.parametrize('r',[1,10,19])
def test_exact_wire_and_pole_schema(tmp_path,r):
    c=cfg();context=base_context(c,r,catalog(),[],tmp_path,{})
    raw=json.loads(MockProvider().propose(context,{})['text'])
    assert decode_wire(encode_proposal(raw),context)==raw
    p,items,_=validate_proposal(raw,context,c,set())
    if p.points[0].poles:
        assert len(items[0].card().exchanges)==1
        bad=copy.deepcopy(raw);bad['points'][0]['poles'][0]['mass_GeV']=0
        with pytest.raises(ValueError):validate_proposal(bad,context,c,set())
        bad=copy.deepcopy(raw);bad['points'][0]['poles'][0]['dark_p']=1
        with pytest.raises(ValueError,match='scalar-density'):validate_proposal(bad,context,c,set())
        with pytest.raises(ValueError,match='disabled'):
            materialize_point(p.points[0],dict(context,pole_search=False),'bad','bad')
        assert structure_id('elastic',p.points[0],'scalar')!=structure_id('elastic',p.points[0],'vector')


def test_unregistered_loops_remain_capability_gaps():
    item,_=control('scalar');card=item.card()
    exchange=card.exchanges[0].model_copy(update={'kind':'scalar_pair_loop_t'})
    with pytest.raises(MissingNuclearResponse):require_registered(card.model_copy(update={'exchanges':(exchange,)}))


def test_certificate_cannot_be_missing_stale_or_incomplete(tmp_path):
    from dm_discovery.three_spin_poles import load_certificate
    from dm_discovery.schemas import digest
    with pytest.raises(ValueError,match='certificate required'):load_certificate(None,'current')
    (tmp_path/'summary.json').write_text(json.dumps(dict(status='passed',source_hash='old',pole_contract_hash=digest(contract()),matching=[])))
    with pytest.raises(ValueError,match='stale'):load_certificate(tmp_path,'current')


@pytest.mark.parametrize('arm',['A','B','D'])
def test_DE_generations_include_pole_coordinates(tmp_path,arm):
    c=cfg(arm,rounds=12,generations=1)
    s=run(ROOT,c,tmp_path/arm)
    assert s['status']=='completed'
    rows=json.loads((tmp_path/arm/'points/0011.json').read_text())
    assert len(rows)==16 and any(p['origin']=='de' for p in rows)
    assert len({p['parameters']['poles'][0]['mass_GeV'] for p in rows})>1


def test_feedback_records_pole_changes_not_identical_contacts():
    item,p=control('fermion');card=item.card()
    a=dict(id='a',family='fermion',branch='elastic',delta_keV=0,status='scored',q=2,reward=1,
        parameters=parameters(card,[],'a0'))
    b=copy.deepcopy(a);b.update(id='b',q=3);b['parameters']['poles'][0]['mass_GeV']=2
    result=combination_comparison(a,b)
    assert result['kind']=='pole_parameter_change' and result['controlled']
    assert flattened(a)!=flattened(b)


def test_C_parallel_pole_only_and_resume(tmp_path):
    # Starting round 1 of this fixture already requests poles, exercising workers.
    from dm_discovery.joint_search import MockEvaluator
    from dm_discovery.three_spin_policy import random_proposal
    c=cfg(rounds=12)
    a=run(ROOT,c,tmp_path/'serial')
    b=run(ROOT,c.model_copy(update={'workers':2}),tmp_path/'parallel')
    assert a['status']==b['status']=='completed' and a['best_q']==b['best_q']
    for r in (10,11,12):
        x=json.loads((tmp_path/f'serial/points/{r:04d}.json').read_text())
        y=json.loads((tmp_path/f'parallel/points/{r:04d}.json').read_text())
        assert [(p['parameters'],p['q']) for p in x]==[(p['parameters'],p['q']) for p in y]
        assert all(p['parameters']['poles'] for p in y)
