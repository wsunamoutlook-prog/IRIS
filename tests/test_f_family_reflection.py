"""Outer-loop tests: mathematical fits, real native compiler/gate checks."""
import copy
import json
from pathlib import Path
import numpy as np
import pytest
from dm_discovery.f_family_schema import FamilyDefinition, FamilyInstance
from dm_discovery.f_family_reflection import (compile_definition, validate_definition, context,
    process, correlation_signature, authorize)
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig, parse_proposal
from dm_discovery.unified_provider import UnifiedMockProvider
from dm_discovery.unified_agent import run
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.exploration_policy import check_candidate

C=lambda x:dict(op='constant',value=x)
P=lambda n:dict(op='parameter',name=n)
mul=lambda *args:dict(op='multiply',args=list(args))


def definition(family='scalar'):
    """F_p=1+a*x, F_n=r*(1+a*x), native scalar, spinor or vector tensors."""
    shape=dict(op='add',args=[C(1),mul(C(.1),dict(op='x'))])
    common=dict(name='family_fixture',mass_GeV=1800.,coefficient_GeV_minus2=1e-10)
    if family=='scalar':
        from dm_discovery.scalar_space import ScalarSpace,ScalarTerm
        card=ScalarSpace(**common,terms=(ScalarTerm(direction='S',proton=shape,neutron=shape),))
    elif family=='vector':
        from dm_discovery.spin_one import VectorSpace,VectorTerm
        card=VectorSpace(**common,terms=(VectorTerm(tensor='I',direction='S',proton=shape,neutron=shape),))
    else:
        from dm_discovery.fermion_space import FermionSpace,ComplexBlock
        from dm_discovery.f_matching import term
        card=FermionSpace(**common,blocks=(ComplexBlock(contact=term('AA'),proton=shape,neutron=shape),))
    base='blocks' if family=='fermion_local' else 'terms'
    t=UnifiedCandidate(id='template',family=family,amplitude_json=card.model_dump_json(),rationale='Controlled compiler fixture',
        coordinates=[dict(path='mass_GeV',lower=1000.,upper=2000.)])
    return FamilyDefinition(name='isospin_correlated_shape',template_json=t.model_dump_json(),
        parameters=[dict(name='a',lower=-.1,upper=.2,seed=.1),dict(name='r',lower=.5,upper=1.5,seed=1.)],
        bindings=[dict(path=base+'.0.proton.args.1.args.0.value',expression=P('a')),
            dict(path=base+'.0.neutron.args.0.value',expression=P('r')),
            dict(path=base+'.0.neutron.args.1.args.0.value',expression=mul(P('a'),P('r')))])


def config(**kwargs):
    return UnifiedConfig(analysis_id='family-reflection-fixture',search_policy='quarter_exploration',
                         family_reflection='every20',**kwargs)


def proposal(d=None):
    return dict(decision='propose',reason='Fixture: persistent shape residual after parameter/boundary checks; test shared isospin shape',
        evidence_rounds=[20],formula='F_p=1+a*x; F_n=r*(1+a*x)',analytic_class='contact',
        construction_json=(d or definition()).model_dump_json())


def accepted(d):
    return dict(status='registered',round=21,family_id=d.identity,signature=correlation_signature(d),
        definition=d.model_dump(mode='json'),proposal=proposal(d),certificate=dict(scope='test registry fixture'))


@pytest.fixture
def root(tmp_path):
    p=tmp_path/'root';(p/'src').mkdir(parents=True);(p/'src/fixture.py').write_text('x=1\n');return p


def invoke(tmp_path,d=None,reflection=None,memory=None,n=21,cfg=None):
    cfg=cfg or config(max_rounds=65);out=tmp_path/'ledger';out.mkdir(exist_ok=True)
    ledger=WorkLedger(out,cfg);memory=memory or []
    ctx=dict(round=n,family_reflection=context(memory,n,cfg))
    raw=dict(reflection_json=json.dumps(reflection or proposal(d)))
    audit=process(dict(status='returned',value=dict(text=json.dumps(raw))),ctx,memory,cfg,ledger)
    return audit,ledger


@pytest.mark.parametrize('family',['scalar','fermion_local','vector'])
def test_exact_family_coefficients_survive_DE_and_independent_compiler_gate(family):
    d=definition(family);item=compile_definition(d)
    coords=item.optimizer_coordinates()[0];coords[-2:]=[.15,1.2]
    card=item.at(coords);base=card.blocks if family=='fermion_local' else card.terms
    for x in (0.,.4,4.):
        np.testing.assert_allclose(base[0].proton.evaluate(x),1+.15*x,rtol=1e-14)
        np.testing.assert_allclose(base[0].neutron.evaluate(x),1.2*(1+.15*x),rtol=1e-14)
    assert item.fitted(coords).card()==card
    cert=validate_definition(d,config())
    assert cert['status']=='validated' and cert['seed_unitarity']['status']=='passed_tested_hard_gate'
    assert len(cert['matrix_comparisons'])==54 and cert['max_matrix_error']<=cert['tolerance']
    assert cert['experimental_fits']==0 and not cert['full_parameter_region_certified']


def test_parameter_dimensions_and_no_arbitrary_code_or_hidden_data_changes():
    d=definition().model_dump()
    for path in ('halo.rho_GeV_cm3','reference_GeV','mass_GeV','max_dimension','exchanges.0.mass_GeV'):
        bad=copy.deepcopy(d);bad['bindings'][0]['path']=path
        with pytest.raises(ValueError,match='dimensionless'):FamilyDefinition.model_validate(bad)
    bad=copy.deepcopy(d);bad['bindings'][0]['expression']={'op':'eval','value':'__import__("os")'}
    with pytest.raises(ValueError):FamilyDefinition.model_validate(bad)
    bad=copy.deepcopy(d);bad['bindings'][0]['expression']={'op':'power','power':-1,'args':[P('a')]}
    with pytest.raises(ValueError):FamilyDefinition.model_validate(bad)
    bad=copy.deepcopy(d)
    for b in bad['bindings']:b['expression']=dict(op='add',args=[P('a'),mul(C(-1),P('a'))])
    with pytest.raises(ValueError,match='used parameters'):FamilyDefinition.model_validate(bad)


def test_unregistered_runtime_and_changed_template_cannot_bypass_registry():
    d=definition();item=compile_definition(d);registry={d.identity:accepted(d)}
    with pytest.raises(ValueError,match='Unregistered'):authorize(item,{})
    authorize(item,registry)
    data=item.card().model_dump(mode='json');data['coefficient_GeV_minus2']*=2
    bad=UnifiedCandidate.model_validate(dict(item.model_dump(),amplitude_json=json.dumps(data)))
    with pytest.raises(ValueError,match='template changed'):authorize(bad,registry)
    coords=list(item.coordinates)+[dict(path=d.bindings[0].path,lower=-1.,upper=1.)]
    with pytest.raises(ValueError,match='correlation'):UnifiedCandidate.model_validate(dict(item.model_dump(),coordinates=coords))


def test_compiler_macro_does_not_cheapen_complexity():
    from dm_discovery.unified_evaluator import complexity
    d=definition();item=compile_definition(d)
    data=item.model_dump();data['family_runtime_json']=None;data['amplitude_json']=item.card().model_dump_json()
    data['coordinates']=[p.model_dump() for p in item.coordinates if not p.path.startswith('family_parameters.')]
    data['coordinates'] += [dict(path=b.path,lower=-1.,upper=2.) for b in d.bindings]
    independent=UnifiedCandidate.model_validate(data)
    assert complexity(item)['score']==complexity(independent)['score']


def test_schedule_pending_invalid_decline_and_ordinary_budget(tmp_path):
    cfg=config(max_rounds=500)
    assert [n for n in range(1,501) if context([],n,cfg)['due']]==list(range(21,501,20))
    audit,ledger=invoke(tmp_path,reflection=dict(decision='propose',reason='try a new cut',formula='log(1-t/M^2)',
        evidence_rounds=[20],analytic_class='new_primitive',required_support=['declared cut and intermediate states']))
    assert audit['status']=='pending_support' and ledger.counters()['reserved']['family_validation']==0
    audit,_=invoke(tmp_path,reflection=dict(decision='decline',reason='No residual evidence for another family',evidence_rounds=[20]))
    assert audit['status']=='declined'
    p=proposal();p['evidence_rounds']=[22]
    assert invoke(tmp_path,reflection=p)[0]['status']=='invalid'
    assert invoke(tmp_path,n=20)[0]['status']=='not_due'
    audit,_=invoke(tmp_path,cfg=config(max_family_validations=0))
    assert audit['status']=='pending_budget'


def test_registration_is_durable_duplicate_jitter_is_not_a_family(tmp_path):
    d=definition();audit,ledger=invoke(tmp_path,d)
    assert audit['status']=='registered'
    again,ledger2=invoke(tmp_path,d)
    assert again==audit and ledger2.counters()['reserved']['family_validation']==1
    altered=d.model_dump();altered['name']='renamed';altered['parameters'][0]['seed']=.123
    other=FamilyDefinition.model_validate(altered)
    assert correlation_signature(other)==correlation_signature(d)
    p=proposal(other);p['evidence_rounds']=[40]
    duplicate,_=invoke(tmp_path,reflection=p,memory=[dict(round=21,family_reflection=audit)],n=41)
    assert duplicate['status']=='redundant'


def test_registered_family_instances_use_regular_parser_and_quota():
    d=definition();registry={d.identity:accepted(d)}
    use=FamilyInstance(id='use_family',family_id=d.identity,parameter_names=['a','r'],parameter_values=[.1,1.],
        optimize_parameters=['a','r'],rationale='Evaluate a validated correlation')
    raw=json.dumps(dict(round=25,memory_hash='0'*64,strategy='test',family_candidates=[use.model_dump(mode='json')]))
    with pytest.raises(ValueError,match='prior round'):parse_proposal(raw,dict(round=25,memory_hash='0'*64),config(),registry={})
    p=parse_proposal(raw,dict(round=25,memory_hash='0'*64),config(),registry=registry)
    audit=check_candidate(p.candidates[0],dict(mode='explore'),[])
    assert audit['novelty']=='new_registered_family'
    assert p.candidates[0].runtime().values=={'a':.1,'r':1.}


class FixtureEvaluator:
    def __init__(self,root,config,ledger):
        self.root=Path(root);self.ledger=ledger;self.null=None
        self.contract=dict(inference_tier='synthetic_test',dataset_hash='f-family-policy-fixture')
    def evaluate(self,item,card):
        def calc():
            q=float(10-(np.log10(card.mass_GeV)-3.15)**2)
            return dict(status='scored',reward=q,q=q,family=item.family,card=card.model_dump(mode='json'))
        return self.ledger.perform('physics',dict(card=card.identity),calc)['value']


class ReflectionFixtureProvider(UnifiedMockProvider):
    """Scripted decisions test mechanics; they are not LLM scientific reasoning."""
    def propose(self,ctx):
        result=super().propose(ctx);p=json.loads(result['text']);n=ctx['round']
        if n==21:
            # The new coverage schedule assigns scalar/exo at round 25. The
            # optional family fixture must respect that same live-agent rule.
            d=definition();template=json.loads(d.template_json)
            card=json.loads(template['amplitude_json'])
            card.update(species='complex_transition',delta_keV=-50.)
            template['amplitude_json']=json.dumps(card)
            d=d.model_copy(update={'template_json':json.dumps(template)})
            p['reflection_json']=json.dumps(proposal(d))
        if n==41:p['reflection_json']=json.dumps(dict(decision='propose',reason='Fixture requires an unimplemented log cut',
            evidence_rounds=[40],formula='F=log(1-t/M^2)',analytic_class='new_primitive',required_support=['cut construction and matching']))
        if n==61:p['reflection_json']=json.dumps(dict(decision='decline',reason='No justified expansion in fixture',evidence_rounds=[60]))
        if n==25:
            reg=ctx['family_reflection']['registry'];assert len(reg)==1
            p['candidates']=[]
            p['family_candidates']=[dict(id='registered_trial',family_id=reg[0]['family_id'],
                parameter_names=['a','r'],parameter_values=[.1,1.],optimize_parameters=['a','r'],rationale='Test actual registered-family evaluation')]
        result['text']=json.dumps(p);return result


def test_full_loop_optional_family_use_and_resume_at_boundary(root,tmp_path):
    cfg=config(max_rounds=65,de_population=5,de_generations=0,max_de_calls=325,max_physics_calls=325)
    out=tmp_path/'resumed';kwargs=dict(evaluator_factory=FixtureEvaluator,provider=ReflectionFixtureProvider())
    a=run(root,cfg,out,pause_after_round=True,**kwargs)
    for _ in range(20):a=run(root,cfg,out,resume=True,pause_after_round=True,**kwargs)
    assert a['rounds_completed']==21 and a['family_extensions']['registered']==1
    a=run(root,cfg,out,resume=True,**kwargs)
    b=run(root,cfg,tmp_path/'direct',**kwargs)
    assert a['status']=='completed' and a['rounds_completed']==65
    assert a['memory']==b['memory'] and a['counters']==b['counters']
    assert a['family_extensions']['decisions']=={'registered':1,'pending_support':1,'declined':1}
    assert a['family_extensions']['evaluated_families']==1
    assert a['counters']['reserved']['family_validation']==1
    assert a['counters']['mock_calls']==65 and a['counters']['real_api_calls']==0
    assert a['search_allocation']['admitted_exploration_fraction']>=.25
    assert a['proposal_validation_failures']==0
    assert run(root,cfg,out,resume=True,**kwargs)['counters']==a['counters']
    assert a['global_pvalue'] is None


def test_bad_optional_reflection_does_not_drop_valid_candidate(root,tmp_path):
    class BadOptional(UnifiedMockProvider):
        def propose(self,ctx):
            r=super().propose(ctx);p=json.loads(r['text'])
            if ctx['round']==21:p['reflection_json']='not a JSON document'
            r['text']=json.dumps(p);return r
    cfg=config(max_rounds=21,de_population=5,de_generations=0,max_de_calls=105,max_physics_calls=105)
    result=run(root,cfg,tmp_path/'invalid',evaluator_factory=FixtureEvaluator,provider=BadOptional())
    assert result['proposal_validation_failures']==0 and result['scored_candidates']==21
    assert result['family_extensions']['decisions']=={'invalid':1}


def test_numerical_registration_failure_gets_no_score(tmp_path,monkeypatch):
    import dm_discovery.unified_evaluator as e
    def numeric(*args):raise ArithmeticError('unresolved cancellation')
    monkeypatch.setattr(e,'audits',numeric)
    a,_=invoke(tmp_path)
    assert a['status']=='validation_failed' and a['failure_class']=='numerical_unresolved'


def test_physical_registration_failure_is_not_numerical(tmp_path,monkeypatch):
    from dm_discovery.unitarity_gate import GateFailure
    import dm_discovery.unified_evaluator as e
    def physical(*args):raise GateFailure('physical_rejection','unitarity','large tree eigenvalue',bound=2.)
    monkeypatch.setattr(e,'audits',physical)
    a,_=invoke(tmp_path)
    assert a['status']=='validation_failed' and a['failure_class']=='physical_rejection'
    assert a['failure']['bound']==2. and 'family_id' not in a


def test_eight_worker_family_DE_matches_serial(root,tmp_path):
    from dm_discovery.unified_agent import optimize
    cfg=config(de_population=8,de_generations=1,de_workers=8,de_updating='deferred',max_de_calls=16,max_physics_calls=16)
    item=compile_definition(definition());out=tmp_path/'parallel';out.mkdir()
    ledger=WorkLedger(out,cfg)
    a=optimize(item,cfg,ledger,FixtureEvaluator(root,cfg,ledger),25)
    serial=cfg.model_copy(update={'de_workers':1});out2=tmp_path/'serial';out2.mkdir()
    second=WorkLedger(out2,serial)
    b=optimize(item,serial,second,FixtureEvaluator(root,serial,second),25)
    assert a==b and ledger.counters()==second.counters()
    assert a['evaluations']==16 and a['fitted_family_candidate']['family_runtime_json']


def test_relabeling_and_reordering_do_not_purchase_family_novelty():
    d=definition();raw=d.model_dump();t=json.loads(raw['template_json']);card=json.loads(t['amplitude_json'])
    # Swap the two arguments of each F sum and update binding addresses.
    for n in ('proton','neutron'):card['terms'][0][n]['args'].reverse()
    t['amplitude_json']=json.dumps(card);raw['template_json']=json.dumps(t)
    for b in raw['bindings']:
        path=b['path'].split('.');path[4]='0' if path[4]=='1' else '1';b['path']='.'.join(path)
    changed=FamilyDefinition.model_validate(raw)
    assert correlation_signature(d)==correlation_signature(changed)


def test_native_registered_pole_and_cut_compositions_keep_their_analytic_checks():
    d=definition();raw=d.model_dump();t=json.loads(raw['template_json']);card=json.loads(t['amplitude_json'])
    # These are already implemented sewn exchanges, not a newly invented loop.
    card['exchanges']=[dict(kind='scalar_pair_loop_t',mass_GeV=2.,dark=1e-12,
        proton=[1e-3,0.],neutron=[1e-3,0.],intermediate_GeV=[.3,.4],kappa_GeV=.01)]
    t['amplitude_json']=json.dumps(card);raw['template_json']=json.dumps(t)
    cert=validate_definition(FamilyDefinition.model_validate(raw),config())
    assert cert['status']=='validated' and cert['seed_unitarity']['status']=='passed_tested_hard_gate'


def test_budget_and_persisted_runtime_cannot_be_changed_by_instance():
    d=definition();reg={d.identity:accepted(d)}
    item=compile_definition(d);raw=item.model_dump();r=json.loads(raw['family_runtime_json'])
    r['values']['a']=1e3;raw['family_runtime_json']=json.dumps(r)
    with pytest.raises(ValueError,match='outside registered'):UnifiedCandidate.model_validate(raw)
    raw=item.model_dump();raw['coordinates']=[dict(path='family_parameters.a',lower=-1.,upper=1.)]
    with pytest.raises(ValueError,match='registered interval'):UnifiedCandidate.model_validate(raw)
    with pytest.raises(ValueError,match='quarter-exploration'):
        UnifiedConfig(analysis_id='bad',family_reflection='every20')


def test_correlated_exchange_family_preserves_sewn_poles():
    from dm_discovery.f_grammar import FCandidate,Exchange
    card=FCandidate(name='sewn_family',mass_GeV=1800.,exchanges=(
        Exchange(kind='scalar',mass_GeV=2.,chi=(1e-6,0.),proton=(1e-6,0.),neutron=(1e-6,0.)),))
    t=UnifiedCandidate(id='sewn_template',family='fermion',amplitude_json=card.model_dump_json(),rationale='Registered on-shell vertices')
    d=FamilyDefinition(name='shared_pole_coupling',template_json=t.model_dump_json(),
        parameters=[dict(name='g',lower=1e-7,upper=2e-6,seed=1e-6)],
        bindings=[dict(path='exchanges.0.chi.0',expression=P('g')),
                  dict(path='exchanges.0.proton.0',expression=P('g')),
                  dict(path='exchanges.0.neutron.0',expression=mul(C(2),P('g')))])
    item=compile_definition(d);e=item.at([1.5e-6]).exchanges[0]
    assert e.chi[0]==e.proton[0]==1.5e-6 and e.neutron[0]==3e-6
    assert e.mass_GeV==2. and e.kind=='scalar'
    cert=validate_definition(d,config())
    assert cert['status']=='validated' and cert['seed_unitarity']['status']=='passed_tested_hard_gate'


def test_registry_context_stays_bounded_with_long_formulas():
    from dm_discovery.unified_context import bounded_context,encode_context
    from dm_discovery.unified_provider import grammar
    memory=[]
    for i in range(24):
        raw=definition().model_dump();raw['name']='family_'+str(i);d=FamilyDefinition.model_validate(raw)
        row=accepted(d);row['round']=21+20*i;row['proposal']['formula']='新函数'*1333
        row['reason']='反馈'*1200
        row['required_support']=['需要校验'*1000]*16
        memory.append(dict(round=row['round'],family_reflection=row,best=None,
            optimization_feedback={'boundary_flags':[dict(path='x'*250,kind='proposal_box',side='upper')]*32}))
    view=context(memory,481,config())
    assert len(view['registry'])==8 and len(view['registry_selection']['all_ids'])==24
    assert all(r['formula_truncated'] for r in view['registry'])
    # A conservative stand-in for the existing ~170 kB complete bin view.
    ctx=dict(round=481,memory=memory,memory_hash='0'*64,grammar=grammar(),
        family_reflection=view,fit_diagnostics={'size_fixture':'x'*180000})
    bounded=bounded_context(ctx,300000)
    assert len(encode_context(bounded).encode())<=300000
    assert bounded['fit_diagnostics']==ctx['fit_diagnostics']


def test_full_sixteen_direction_family_is_not_limited_by_formal_target_count():
    from dm_discovery.f_grammar import FCandidate,FBlock
    card=FCandidate(name='all_generic_directions',mass_GeV=1800.,
        blocks=tuple(FBlock(direction=i) for i in range(16)))
    t=UnifiedCandidate(id='all16',family='fermion',amplitude_json=card.model_dump_json(),rationale='Support tracing only',
        coordinates=[dict(path='mass_GeV',lower=1000.,upper=2000.)])
    d=FamilyDefinition(name='all16_shared_shape',template_json=t.model_dump_json(),
        parameters=[dict(name='g',lower=.1,upper=2.,seed=1.)],
        bindings=[dict(path=f'blocks.{i}.{n}.value',expression=P('g')) for i in range(16) for n in ('proton','neutron')])
    item=compile_definition(d)
    assert len(item.coordinates)==2 and len(d.bindings)==32
    assert len(correlation_signature(d))==64
    # This checks the compiler/support accounting, not full nuclear eligibility
    # or physical validity of this particular sixteen-direction combination.


def test_fixed_native_value_cannot_escape_registered_parameter_box():
    d=definition();item=compile_definition(d);data=item.model_dump()
    card=json.loads(data['amplitude_json']);card['mass_GeV']=3000.
    data['amplitude_json']=json.dumps(card)
    data['coordinates']=[p for p in data['coordinates'] if p['path']!='mass_GeV']
    bad=UnifiedCandidate.model_validate(data)
    with pytest.raises(ValueError,match='Fixed family coordinate'):
        authorize(bad,{d.identity:accepted(d)})
