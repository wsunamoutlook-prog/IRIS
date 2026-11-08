"""Physical coordinate checks and offline search tests, not discovery evidence."""
import copy
import json
import numpy as np
import pytest
from dm_discovery.schemas import digest
from dm_discovery.cpl_policy import (VERSION,COUNTS,SECTORS,EXCHANGE_DIRECTIONS,
    CPLPolicyConfig,UnsupportedConstruction,_mask,select_context,materialize,
    check_candidate,distribution,audit_draw)
from dm_discovery.unified_schema import UnifiedConfig,parse_proposal
from dm_discovery.unified_provider import UnifiedMockProvider
from dm_discovery.unified_agent import run
from test_unified_agent import FixtureEvaluator,root


def config(**kw):
    return UnifiedConfig(analysis_id='cpl-fixture',search_policy='three_spin_cpl',
        cpl_policy=CPLPolicyConfig(warmup_rounds=4),**kw)


def control(family,sector='CPL',delta=0.,directions=None):
    """Explicit coverage fixture; never counted as a random discovery draw."""
    p=select_context([],1,config(max_polynomial_degree=0));d=p['draw']
    indices=EXCHANGE_DIRECTIONS[family] if directions is None else directions
    mask=[i in indices for i in range(COUNTS[family])]
    d.update(family=family,mask=mask,sectors=sector,variables='t',mass_GeV=1000.,delta_keV=delta,
        branch='elastic' if not delta else 'endo' if delta>0 else 'exo',
        functions=[{n:[[0,0,.2]] if on else [] for n in ('proton','neutron')} for on in mask],
        exchanges=[dict(direction=i,mass_GeV=2.,dark=1e-4 if family=='fermion' else .5,
            proton=1e-4 if family=='fermion' else .7,neutron=-2e-4 if family=='fermion' else -.4,
            intermediate_GeV=[.5,.7],kappa_GeV=.1) for i in indices if i in EXCHANGE_DIRECTIONS[family]])
    p['draw_hash']=digest(d);return p


@pytest.mark.parametrize('family',COUNTS)
def test_mask_uniformity_all_directions_and_unlimited_support(family):
    n=COUNTS[family];rng=np.random.default_rng(1022)
    masks=np.array([_mask(rng,[.5]*n) for _ in range(10000)])
    assert np.max(abs(masks.mean(axis=0)-.5))<.018
    assert abs(masks.sum(axis=1).mean()-n/2)<.1
    assert masks.sum(axis=1).max()>3


@pytest.mark.parametrize('family',COUNTS)
@pytest.mark.parametrize('sector',('C','P','CP','PL','CPL'))
def test_three_spin_materialization_independent_parameters_and_exact_support(family,sector):
    p=control(family,sector);item=materialize(p);card=item.card()
    initial,bounds=item.optimizer_coordinates()
    assert item.at(initial).identity==card.identity
    assert check_candidate(item,p)['admitted']
    paths=[c.path for c in item.coordinates]
    if 'C' in sector:assert any('.value' in v for v in paths)
    if 'P' in sector:assert any(v.startswith('exchanges.') and v.endswith('.mass_GeV') for v in paths)
    if 'L' in sector:
        assert any(v.endswith('.kappa_GeV') for v in paths)
        assert len([v for v in paths if 'intermediate_GeV' in v])==2*len(card.exchanges)
    from dm_discovery.amplitude_space import ElasticPoint,chart
    from dm_discovery.physics import MN_GEV
    from dm_discovery.spin_zero import scalar_chart
    from dm_discovery.spin_one import chart as vector_chart
    from dm_discovery.vector_chart import CONVERSION
    point=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.12,cos_theta=.2)
    A=chart(point) if family=='fermion' else scalar_chart(point) if family=='scalar' else vector_chart(point,.25)@CONVERSION
    for N in ('proton','neutron'):
        M=card.matrix(point,N).ravel();scale=np.linalg.norm(A,axis=0)
        F=np.linalg.solve(A/scale,M)/scale
        assert np.linalg.norm(A@F-M)<1e-11*np.linalg.norm(M)
        off=np.array([not a for a in p['draw']['mask']])
        assert np.linalg.norm((A[:,off]*F[off]).sum(axis=1))<1e-9*np.linalg.norm(M)
    # Zero loop coupling must recover the registered tree, without double count.
    if 'L' in sector:
        data=card.model_dump(mode='json')
        for e in data['exchanges']:e['kappa_GeV']=0.
        zero=type(card).model_validate(data)
        if family=='fermion':
            from dm_discovery.f_loops import tree_card
            tree=tree_card(card);expected=tree.matrix(point)
        else:expected=card.matrix(point,tree=True)
        assert np.allclose(zero.matrix(point),expected,rtol=1e-12,atol=1e-25)


@pytest.mark.parametrize('family',COUNTS)
@pytest.mark.parametrize('sector',('L','CL'))
def test_no_silent_tree_addition_for_loop_only(family,sector):
    with pytest.raises(UnsupportedConstruction,match='standalone'):
        materialize(control(family,sector))


def test_no_silent_mask_change_for_unsupported_pole():
    p=control('fermion','P',directions=(0,15))
    with pytest.raises(UnsupportedConstruction,match='No truncation'):
        materialize(p)
    assert p['draw']['mask'][15]


def test_full_vector_chart_rank_reverse_relations_and_mass_dimensions():
    from dm_discovery.vector_chart import CONVERSION,matrix
    from dm_discovery.spin_one import chart,reverse_point,VectorSpace,VectorTerm
    from dm_discovery.amplitude_extensions import TransitionPoint
    from dm_discovery.physics import MN_GEV
    for delta in (0.,.00035,-.00035):
        p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta,m_target=MN_GEV,sqrt_s=1000+MN_GEV+.2,cos_theta=.23)
        A=chart(p,.25)@CONVERSION
        assert np.linalg.matrix_rank(A/np.linalg.norm(A,axis=0))==36
        rev=reverse_point(p)
        for a in range(36):
            M=matrix(p,.25,a)
            assert np.linalg.norm(matrix(rev,.25,a)-M.conj().T)<2e-12*np.linalg.norm(M)
        # Unit rescaling: normalized covariants have mass dimension two.
        k=3.;pp=TransitionPoint(m_chi=k*p.m_chi,m_chi_out=k*p.m_chi_out,m_target=k*p.m_target,sqrt_s=k*p.sqrt_s,cos_theta=p.cos_theta)
        assert np.allclose(chart(pp,k*.25)@CONVERSION,k*k*A,rtol=2e-10,atol=1e-18)
    with pytest.raises(ValueError,match='crossing'):
        VectorSpace(name='not_certified_real',mass_GeV=1000,max_dimension=12,species='real_elastic',terms=(VectorTerm(chart_direction=0),))


@pytest.mark.parametrize('direction',(16,17))
def test_vector_indexed_Q_matches_existing_verified_regular_response(direction):
    from dm_discovery.spin_one import VectorTerm,VectorSpace,compile_irreducible
    from dm_discovery.f_grammar import Expression
    t=VectorTerm(chart_direction=direction)
    c=VectorSpace(name='indexed_Q',mass_GeV=1000,max_dimension=12,terms=(t,))
    old=c.model_copy(update={'terms':(VectorTerm(tensor='Q',direction='SP'[direction-16]),)})
    a=compile_irreducible(c)(np.array([-.01,-.04]));b=compile_irreducible(old)(np.array([-.01,-.04]))
    for key in set(a)|set(b):assert np.allclose(a.get(key,0),b.get(key,0),rtol=2e-6,atol=1e-16)


def test_seven_sector_draws_replay_and_no_failure_reweighting():
    cfg=config(max_polynomial_degree=0);rows=[]
    for f in COUNTS:
        p=control(f);item=materialize(p)
        rows.append(dict(search_audit=check_candidate(item,p),best=dict(status='scored',q=9.,reward=9.,card=item.card().model_dump(mode='json'))))
    state=distribution(rows,cfg)
    assert state['scored_training_rows']==3
    failed=copy.deepcopy(rows[0]);failed['best']['status']='unsupported_physics';failed['best']['reward']=-1e100
    assert state==distribution(rows+[failed],cfg)
    policies=[select_context(rows,i,cfg) for i in range(1,45)]
    for i in range(4,44,4):
        assert policies[i]['phase']=='quota_uniform'
        assert sum(p['uniform'] for p in policies[i:i+4])==1
    assert select_context(rows,5,cfg)['draw']==select_context([],5,cfg)['draw']
    draws=[select_context([],i,cfg)['draw'] for i in range(1,501)]
    assert {d['sectors'] for d in draws}==set(SECTORS)
    assert {d['family'] for d in draws}==set(COUNTS)


def test_graph_resume_retains_unsupported_draws_and_continues(root,tmp_path):
    cfg=config(max_rounds=16,max_polynomial_degree=0,de_generations=0,max_de_calls=100)
    kw=dict(evaluator_factory=FixtureEvaluator)
    run(root,cfg,tmp_path/'a',pause_after_round=True,**kw)
    a=run(root,cfg,tmp_path/'a',resume=True,**kw)
    b=run(root,cfg,tmp_path/'b',**kw)
    assert a['status']=='completed' and a['rounds_completed']==16
    assert a['memory']==b['memory'] and a['counters']==b['counters']
    assert a['proposal_validation_failures']==0
    assert a['unsupported_construction_attempts']>0 and a['scored_candidates']>0
    assert a['search_allocation']['attempts']==16
    assert a['counters']['real_api_calls']==0
    from dm_discovery.unified_campaign import validation_streak
    failures=[r for r in a['memory'] if r.get('construction_failure')]
    assert validation_streak(failures*4)==0


def test_null_mask_no_evaluator_and_no_redraw(root,tmp_path,monkeypatch):
    import dm_discovery.cpl_policy as cp
    monkeypatch.setattr(cp,'_mask',lambda rng,p:[False]*len(p))
    class NoPhysics(FixtureEvaluator):
        def evaluate(self,*a):pytest.fail('Null proposal cannot be normalized as signal')
    result=run(root,config(max_rounds=5),tmp_path/'null',evaluator_factory=NoPhysics)
    assert result['search_allocation']['all_zero_proposals']==5
    assert result['counters']['reserved']['de']==0


def test_offline_api_envelope_and_replacement_guard():
    cfg=config();p=control('scalar');ctx=dict(round=1,memory_hash=digest([]),search_policy=p)
    reply=UnifiedMockProvider().propose(ctx)
    item=parse_proposal(reply['text'],ctx,cfg).candidates[0]
    assert check_candidate(item,p)['admitted']
    bad=json.loads(reply['text']);bad.update(use_policy_candidate=False,candidates=[item.model_dump(mode='json')])
    with pytest.raises(ValueError,match='cannot replace'):parse_proposal(json.dumps(bad),ctx,cfg)
    with pytest.raises(ValueError,match='every independent'):
        check_candidate(item.model_copy(update={'coordinates':item.coordinates[:1]}),p)


def test_small_hierarchical_loop_relative_accuracy():
    from dm_discovery.f_loops import ScalarPairSelfEnergy
    loop=ScalarPairSelfEnergy(mediator_GeV=4.258887194603874,
        intermediate_GeV=297.26467964431373,second_intermediate_GeV=2.361160514336638,
        kappa_GeV=9.40214431844193)
    for t in (-.00025,-.01,-.05,-.175):
        expected=loop.spacelike_dispersion(t)
        assert abs(loop.self_energy(t).real/expected-1)<2e-7
    assert loop.self_energy(0)==0j


def test_unresolved_loop_integral_is_numerical_failure(monkeypatch):
    import dm_discovery.f_loops as loops
    def unresolved(*args,**kwargs):
        return (1.,1.,{},'The integral did not converge')
    monkeypatch.setattr(loops,'quad',unresolved)
    # Unique inputs avoid a previously cached successful integral.
    with pytest.raises(ArithmeticError,match='quadrature unresolved'):
        loops.pair_bubble_subtracted(-.123456789,.987654321,.456789123)
