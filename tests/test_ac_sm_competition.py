"""SM routes, frozen likelihoods and actual A/C wire envelopes; no paid calls."""
import copy
import json
from pathlib import Path
import numpy as np
import pytest
from dm_discovery.sm_competition import Choice,SCENARIOS,FAMILIES,wrap,unwrap,envelope_schema,research_result
from dm_discovery.agent_structure import mock_proposal,response_schema
from dm_discovery.three_spin_policy import catalog
from dm_discovery.schemas import digest
from dm_discovery.joint_search import run as joint_run, runtime_config
from cluster import a_agent_structure as A,c_agent_structure as C

ROOT=Path(__file__).resolve().parents[1]


def context(tmp_path,arm='A'):
    runner=A if arm=='A' else C
    cfg=runner.config(2,1,sm_competition=True)
    return cfg,runner.context_factory('54')(cfg,1,catalog(),[],tmp_path,{})


@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('kind',['background_only','research_only','dm_plus_background'])
def test_native_envelope(tmp_path,arm,kind):
    cfg,ctx=context(tmp_path,arm)
    raw=wrap(ctx,mock_proposal(ctx) if kind=='dm_plus_background' else None,kind=kind)
    choice,amp=unwrap(raw,ctx)
    assert (amp is None)==(kind!='dm_plus_background')
    assert len(ctx['sm_competition']['families'])==6
    assert cfg.points_per_round==(400 if arm=='A' else 1000)
    assert set(envelope_schema(response_schema())['required'])==set(raw)
    if choice.kind=='research_only':assert research_result(choice)['q'] is None
    for bad in [dict(raw,round=2),dict(raw,memory_hash='0'*64),dict(raw,extra=1)]:
        with pytest.raises(ValueError):unwrap(bad,ctx)
    bad=copy.deepcopy(raw);bad['explanation']['scenario']='free_tail'
    with pytest.raises(ValueError):unwrap(bad,ctx)


@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('kind',['background_only','research_only','dm_plus_background'])
def test_actual_provider_wire(tmp_path,arm,kind):
    from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
    from dm_discovery.joint_transport import encode_proposal
    cfg,ctx=context(tmp_path,arm);amp=mock_proposal(ctx) if kind=='dm_plus_background' else None
    wire=named_base_from_vector(encode_proposal(amp)) if arm=='C' and amp is not None else amp
    expected=wrap(ctx,amp,kind=kind);response=wrap(ctx,wire,kind=kind);sent=[]
    def transport(path,key,payload):
        sent.append(payload)
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(response))])
    reply=SonnetProvider('offline-placeholder',arm=arm,transport=transport).propose(ctx,envelope_schema(response_schema()))
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    assert json.loads(reply['text'])==expected
    assert 'amplitude' in sent[0]['output_config']['format']['schema']['properties']
    assert 'ONLY to dm_plus_background' in sent[0]['system']
    assert len(sent[0]['messages'][0]['content'].encode())<300000


class SequenceProvider:
    offline=True
    def __init__(self):self.calls=[]
    def propose(self,ctx,schema):
        self.calls.append(ctx['round'])
        kind={1:'background_only',2:'research_only'}.get(ctx['round'],'dm_plus_background')
        return dict(text=json.dumps(wrap(ctx,mock_proposal(ctx) if kind=='dm_plus_background' else None,kind=kind)))


@pytest.mark.parametrize('arm',['A','C'])
def test_graph_background_research_dm_budget_resume(tmp_path,arm):
    runner=A if arm=='A' else C;p=SequenceProvider();out=tmp_path/arm
    kwargs=dict(rounds=3,workers=1,coverage_detail='54',provider=p,sm_competition=True)
    summary=runner.run(ROOT,out,**kwargs)
    assert summary['point_evaluations']==(400 if arm=='A' else 1000)
    assert summary['mock_calls']==3 and summary['api_calls_reserved']==0
    assert summary['sm_competition']['background_rounds']==1
    assert summary['sm_competition']['research_rounds']==1
    assert summary['best_q'] is None and summary['best_reward'] is None
    rows=[json.loads((out/'rounds'/f'{r:04d}.json').read_text()) for r in range(1,4)]
    assert rows[0]['family'] is None and rows[0]['points_ref'] is None
    assert rows[1]['sm_result']['q'] is None
    assert rows[2]['family']=='scalar'  # background focus cannot consume a spin category
    assert rows[2]['best_q']['background_scenario']=='reference'
    ctx=json.loads((out/'contexts/0003.json').read_text())
    assert ctx['agent_structure']['completed_cells']==0
    before=(out/'work.jsonl').read_bytes()
    again=runner.run(ROOT,out,resume=True,**kwargs)
    assert again['point_evaluations']==summary['point_evaluations'] and p.calls==[1,2,3]
    assert before==(out/'work.jsonl').read_bytes()
    with pytest.raises((ValueError,RuntimeError)):
        runner.run(ROOT,out,resume=True,**dict(kwargs,sm_competition=False))


@pytest.fixture(scope='module')
def experiment():
    from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
    from dm_discovery.unified_schema import UnifiedConfig
    e=ThreeSpinEvaluator(ROOT,UnifiedConfig(analysis_id='sm_fixture',detector_response='eft2024_moments'),None)
    return e


@pytest.mark.parametrize('scenario',list(SCENARIOS))
def test_real_inputs_no_double_count_independent_nll_gradient(experiment,scenario):
    from dm_discovery.sm_competition_evaluator import engine_for,diagnostics
    ref=experiment.exp.make(experiment.dummy,'neutron_tagged')
    e=engine_for(experiment.exp,experiment.dummy,scenario)
    assert e.dataset_hash==ref.dataset_hash
    np.testing.assert_array_equal(e.counts,ref.counts)
    np.testing.assert_array_equal(e.keep,ref.keep)
    assert {s.name:int(sum(s.counts)) for s in e.spec.samples}==dict(science=1710,prompt=66,delayed=55,AC_UDT=3,MSSI_disjoint=25)
    assert len({c.name for c in e.spec.components})==len(e.spec.components)
    x=e.initial.copy();x[e.index['signal_strength']]=0.
    value=e.evaluate(x);d=diagnostics(e,dict(evaluation=value))
    assert d['independent_nll_error']<1e-8
    components=e.prediction(x)[2]
    assert 'neutron' not in components and len([k for k in components if k.startswith('neutron_')])==9
    assert len([k for k in components if k.startswith('atmospheric_band_')])==(4 if SCENARIOS[scenario]['free'] else 1)
    names=('gain1_z','gain2_z','extra_survival')
    for name in names:
        i=e.index[name];eps=1e-5;lo=x.copy();hi=x.copy();lo[i]-=eps;hi[i]+=eps
        numerical=(e._compute(hi)[0]-e._compute(lo)[0])/(2*eps)
        assert numerical==pytest.approx(value['gradient'][i],rel=3e-5,abs=2e-4)
    if scenario=='reference':
        np.testing.assert_array_equal(e.evaluate(x)['expected'],ref.evaluate(x)['expected'])
        assert e.evaluate(x)['nll']==ref.evaluate(x)['nll']
    for name in ('MSSI_control_wall','MSSI_control_rfr'):
        assert next(c for c in e.spec.components if c.name==name)==next(c for c in ref.spec.components if c.name==name)
    if SCENARIOS[scenario]['free']:assert 'atmospheric_NR' not in e.spec.auxiliary.names
    else:np.testing.assert_array_equal(e.cov,ref.cov)


def test_cache_identity_bound_to_background(tmp_path):
    from dm_discovery.agent_structure import resolve
    from dm_discovery.joint_policy import validate_proposal
    cfg,ctx=context(tmp_path);raw=mock_proposal(ctx)
    native,ctx=resolve(raw,ctx,cfg,set());_,items,_=validate_proposal(native,ctx,cfg,set())
    item=items[0];a=item.model_copy(update={'sm_scenario':'reference'});b=item.model_copy(update={'sm_scenario':'joint_SM'})
    assert len({item.identity,a.identity,b.identity})==3
    assert item.card().identity==a.card().identity==b.card().identity


def test_backgrounds_cannot_masquerade_as_dm_or_new_prior(tmp_path):
    _,ctx=context(tmp_path)
    bad=wrap(ctx,mock_proposal(ctx),kind='background_only')
    with pytest.raises(ValueError,match='dummy'):unwrap(bad,ctx)
    bad=wrap(ctx,None,kind='background_only');bad['explanation']['required_inputs']=['unavailable calibration']
    with pytest.raises(ValueError,match='Missing-input'):unwrap(bad,ctx)


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('scenario',list(SCENARIOS))
def test_same_scenario_delegate_and_cache_contract(experiment,monkeypatch,family,scenario):
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
    from benchmarks.three_spin_pole_checks_20261027 import control
    e=object.__new__(SMCompetitionEvaluator);e.__dict__.update(experiment.__dict__)
    e.null={s:dict(status='scored',fit={'evaluation':{'nll':float(i)}}) for i,s in enumerate(SCENARIOS)}
    item,_=control(family,'CP');item=item.model_copy(update={'sm_scenario':scenario})
    seen=[]
    def score(delegate,received,card):
        seen.append(delegate)
        assert received.sm_scenario==delegate.contract['active_sm_scenario']==scenario
        assert delegate.null is e.null[scenario]['fit']
        assert delegate.exp.scenario==scenario
        return dict(status='scored',q=2.,reward=1.7)
    monkeypatch.setattr(ThreeSpinEvaluator,'evaluate',score)
    row=e.evaluate(item,item.card())
    assert row['paired_null_hash']==digest(e.null[scenario]['fit'])
    assert row['q']==2 and row['reward']==1.7
    assert seen[0].contract['background_hash']!=e.contract['background_hash']


def test_failed_null_stays_unscored_and_research_does_not_score(experiment):
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    from benchmarks.three_spin_pole_checks_20261027 import control
    e=object.__new__(SMCompetitionEvaluator);e.__dict__.update(experiment.__dict__)
    e.null={s:dict(status='numerical_unresolved',q=None,reward=None,reason='fixture failure') for s in SCENARIOS}
    item,_=control('scalar','C');item=item.model_copy(update={'sm_scenario':'reference'})
    assert e.evaluate(item,item.card())['q'] is None
    choice=Choice.model_validate(wrap({'round':1,'memory_hash':'0'*64},None,kind='background_only')['explanation'])
    result=e.background(choice)
    assert result['physical_exclusion'] is False and result['status']=='numerical_unresolved'


def test_cross_background_comparisons_are_inconclusive():
    from dm_discovery.joint_memory import combination_comparison,compare_relationships
    from dm_discovery.joint_policy import Relationship
    base=dict(status='scored',family='scalar',branch='elastic',structure_id='same',delta_keV=0.,origin='agent',
        q=4.,reward=3.8,parameters=dict(mass_GeV=1000.,splitting_coordinate=0.,selected=[]),background_scenario='reference')
    a=dict(base,id='a',label='a0');b=dict(base,id='b',label='a1',q=9.,background_scenario='joint_SM')
    result=combination_comparison(a,b)
    assert result['delta_q'] is None and result['controlled'] is False
    claim=Relationship(hypothesis='test',left='batch:a0',right='batch:a1',expected='less')
    assert compare_relationships([claim],[a,b],[])[0]['reason'].startswith('different_background')


def test_scenario_tag_cannot_use_legacy_evaluator(experiment):
    from benchmarks.three_spin_pole_checks_20261027 import control
    item,_=control('scalar','C');item=item.model_copy(update={'sm_scenario':'joint_SM'})
    with pytest.raises(ValueError,match='scenario-bound'):experiment.evaluate(item,item.card())


def test_sm_rounds_do_not_spend_dm_exploration_clock(tmp_path):
    from dm_discovery.agent_structure import build_context
    cfg,ctx=context(tmp_path)
    history=[dict(round=i,policy={},sm_choice=wrap(ctx,None,kind='background_only')['explanation']) for i in range(1,9)]
    later=build_context(cfg,9,catalog(),history,tmp_path,{},detail='54')
    assert later['allocation_protocol']['dm_attempt_index']==1
    assert later['agent_structure']['completed_cells']==0


@pytest.mark.parametrize('arm',['A','C'])
def test_long_history_actual_wire_full_maps_and_conditional_scoreboards(tmp_path,arm):
    from cluster.test_c_agent_transport import f
    from dm_discovery.joint_context import bounded_context,encoded,unpack_diagnostics
    from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
    from dm_discovery.joint_transport import encode_proposal
    history=f.covered_history()
    for i in range(55,100):
        row=copy.deepcopy(history[i%54]);row['round']=i;history.append(row)
    runner=A if arm=='A' else C;cfg=runner.config(100,1,sm_competition=True)
    for row in history:
        s=list(SCENARIOS)[row['round']%6]
        row['sm_choice']=wrap({'round':row['round'],'memory_hash':'0'*64},scenario=s)['explanation']
        row['evaluations']=cfg.points_per_round;row['outcome_counts']={'scored':cfg.points_per_round}
        row['best_q']=dict(status='scored',q=4.,reward=3.8,background_scenario=s)
    base=runner.context_factory('54')(cfg,100,catalog(),history,tmp_path,{})
    diag=json.loads((ROOT/'benchmarks/novel_theory_20261029/round47_context_fixture.json').read_text())['diagnostics']
    if arm=='C':
        ctx=bounded_context(base,history,[],diag,cfg)
        assert encoded(unpack_diagnostics(ctx['fit_diagnostics']))==encoded(diag)
        assert ctx['coverage']['best_q'] is None
    else:ctx=base
    assert all(r['best'] is None for r in ctx['agent_structure']['coverage'].values())
    assert all(r['best_q'] is None for r in ctx['policy']['allocation'].values())
    native=mock_proposal(ctx)
    from dm_discovery.novel_theory import descriptor
    p=native['points'][0]
    sid=descriptor(native['family'],native['branch'],p['selected'],len(p['poles']))['structure_id']
    if any(row['structure_id']==sid for row in history):native.update(mode='revisit',revisit_structure=sid)
    wire=named_base_from_vector(encode_proposal(native)) if arm=='C' else native
    sent=[]
    def transport(path,key,payload):
        sent.append(payload)
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wrap(ctx,wire)))])
    reply=SonnetProvider('offline-placeholder',arm=arm,transport=transport).propose(ctx,envelope_schema(response_schema()))
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    assert len(sent[0]['messages'][0]['content'].encode())<cfg.context_bytes


def test_sm_c_short_reply_charged_once_no_refill_or_retry(tmp_path):
    from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
    from dm_discovery.joint_transport import encode_proposal
    from cluster.c_novelty_20261029 import BoundaryPause
    calls=[]
    def transport(path,key,payload):
        ctx=json.loads(payload['messages'][0]['content']);calls.append(ctx['round'])
        wire=named_base_from_vector(encode_proposal(mock_proposal(ctx)));wire['rows']=wire['rows'][:16]
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wrap(ctx,wire)))])
    provider=SonnetProvider('offline-placeholder',arm='C',transport=transport);out=tmp_path/'underflow'
    for resume in (False,True):
        with pytest.raises(BoundaryPause,match='charged_no_retry'):
            C.run(ROOT,out,rounds=2,workers=1,provider=provider,resume=resume,sm_competition=True)
        assert calls==[1]
    entries=[json.loads(s) for s in (out/'work.jsonl').read_text().splitlines()]
    assert [(e['kind'],e['event']) for e in entries]==[('provider','reserved'),('provider','completed')]
    row=json.loads((out/'rounds/0001.json').read_text())
    assert row['validation_error'] and row['points_ref'] is None


def test_conditional_champions_never_mix_q_and_reward():
    from dm_discovery.joint_context import coverage
    from dm_discovery.joint_memory import layered_candidates
    base=dict(status='scored',family='scalar',branch='elastic',structure_id='same',delta_keV=0.,origin='agent',
        parameters=dict(mass_GeV=1000.,splitting_coordinate=0.,selected=[]),round=1)
    points=[dict(base,id='a',q=4.,reward=3.8,background_scenario='reference'),
            dict(base,id='b',q=9.,reward=8.5,background_scenario='joint_SM')]
    info=coverage([],points,dict(sm_competition=True,policy={'branch':'elastic'}))
    assert info['best_q'] is None and info['best_reward'] is None
    assert info['best_by_background']['reference']['q']['reward']==3.8
    lanes=layered_candidates(points,[],'elastic')
    assert lanes[0][0]=='conditional_background_champions' and len(lanes[0][1])==2
