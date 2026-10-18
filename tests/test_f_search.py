"""Full-spin, NR, response, reward and feedback tests; no live API or significance toys."""
from pathlib import Path
import json
import numpy as np
import pytest
from scipy.integrate import quad
from dm_discovery.f_grammar import Expression,FBlock,FCandidate,Exchange,candidate_audit
from dm_discovery.f_matching import block_match,compile_nr,matching_audit,term,nr_matrices,OPS
from dm_discovery.amplitude_space import ElasticPoint,chart,aa_f,regular_term
from dm_discovery.f_nuclear import SpinBank,recoil_rate,velocity_moment,response_amplitudes
from dm_discovery.physics import MN_GEV,Halo,speed_pdf,C_KMS
from dm_discovery.f_agent import FSearchConfig,FMockProvider,FProposal,run,context_for
from dm_discovery.agent_providers import ProviderConfig,strict_json
from dm_discovery.schemas import digest
ROOT=Path(__file__).resolve().parents[1]

def const(x):return Expression(op='constant',value=x)
def card(name='test',**kw):return FCandidate(name=name,**kw)

@pytest.mark.parametrize('direction',range(16))
def test_all_sixteen_directions_can_be_proposed_and_reconstruct(direction):
    c=card(blocks=(FBlock(direction=direction),));k=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.15,cos_theta=.3)
    f=c.f_vector(k)['F'];assert np.count_nonzero(f)==1 and f[direction]==1e-8
    np.testing.assert_allclose(c.matrix(k).ravel(),chart(k)@f,rtol=1e-13)


def test_polynomial_expression_is_compositional_and_canonical():
    x=Expression(op='x');y=Expression(op='y')
    e=Expression(op='multiply',args=(Expression(op='add',args=(x,const(-2))),Expression(op='power',power=3,args=(y,))))
    assert e.evaluate(3,2)==8 and e.degree==4 and e.uses_s
    assert e.polynomial()=={(1,3):1.,(0,3):-2.}
    with pytest.raises(ValueError):Expression(op='divide',args=(x,y))
    with pytest.raises(ValueError):Expression(op='constant',value=float('nan'))
    with pytest.raises(ValueError):Expression(op='power',power=-1,args=(x,))
    with pytest.raises(ValueError):Expression(op='constant',value=1,args=(x,))
    with pytest.raises(ValueError):Expression(op='__import__')


def test_mass_dimension_and_special_limits():
    expression=Expression(op='add',args=(const(2),Expression(op='x'),Expression(op='power',power=2,args=(Expression(op='y'),))))
    c=card(blocks=(FBlock(contact=term('AA'),proton=expression,neutron=expression),FBlock(direction=7)))
    k=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.2,cos_theta=.3)
    scaled=c.model_copy(update={'mass_GeV':2000,'reference_GeV':2.,'coefficient_GeV_minus2':2.5e-9})
    kk=k.model_copy(update={'m_chi':2000,'m_target':2*MN_GEV,'momentum':.4})
    np.testing.assert_allclose(c.matrix(k),scaled.matrix(kk),rtol=2e-13,atol=1e-16)
    for p,z in ((0,1),(.2,1),(.2,-1),(1e-10,.4)):
        assert np.isfinite(c.matrix(k.model_copy(update={'momentum':p,'cos_theta':z}))).all()


def test_correlated_aa_and_complexity_not_active_support():
    c=card(blocks=(FBlock(contact=term('AA')),));k=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.3,cos_theta=.3)
    f=aa_f(k,1e-8);assert np.count_nonzero(f)==6
    np.testing.assert_allclose((chart(k)@f).reshape(4,4),c.matrix(k),rtol=2e-7,atol=1e-13)
    assert c.complexity()['regular_blocks']==1
    duplicate=card(blocks=(FBlock(contact=term('AA'),proton=const(.5),neutron=const(.5)),)*2)
    assert duplicate.complexity()==c.complexity()

@pytest.mark.parametrize('name,expected',[('SS',{1:1}),('SP',{10:-1}),('PS',{11:MN_GEV/1000}),('PP',{6:MN_GEV/1000}),('AA',{4:-4}),('VV',{1:1}),('TT',{4:8}),('VA',{7:-2,9:-2*MN_GEV/1000}),('AV',{8:2,9:-2})])
def test_independent_leading_bilinear_matches(name,expected):
    b=FBlock(contact=term(name));r=block_match(b,1000.)
    got={t['operator']:t['coefficient'] for t in r['terms']}
    assert got==pytest.approx(expected,rel=2e-8,abs=1e-12)
    c=card(blocks=(b,));coef,_=compile_nr(c);assert matching_audit(c,coef)['maximum_relative_error']<.04


def test_generic_nr_pauli_basis_and_unsupported_velocity_current():
    matrices=nr_matrices([0,0,.2],[.01,0,0]);X=np.column_stack([matrices[i].ravel() for i in OPS]);X/=np.linalg.norm(X,axis=0)
    assert np.linalg.matrix_rank(X)==16
    with pytest.raises(NotImplementedError,match='higher-velocity'):compile_nr(card(blocks=(FBlock(direction=15),)))
    with pytest.raises(NotImplementedError,match='s-dependent'):compile_nr(card(blocks=(FBlock(direction=0,proton=Expression(op='y')),)))


def test_cancelled_leading_amplitude_never_receives_fake_zero_signal():
    c=card(blocks=(FBlock(contact=term('SS')),FBlock(contact=term('VV'),proton=const(-1),neutron=const(-1))))
    coef,_=compile_nr(c)
    from dm_discovery.amplitude_numerics import NumericalAmplitudeError
    # The precision guard may now reject before the leading-NR remainder gate.
    # Neither result is a zero signal or a physical exclusion.
    with pytest.raises((NotImplementedError,NumericalAmplitudeError),match='remainder|cancellation'):matching_audit(c,coef)


def test_tree_bound_and_loop_physical_metadata():
    good=card(blocks=(FBlock(contact=term('AA')),))
    assert candidate_audit(good,momenta=(.15,))['status']=='passed_finite_domain'
    bad=good.model_copy(update={'coefficient_GeV_minus2':1.,'blocks':(FBlock(contact=term('AA'),proton=const(100),neutron=const(100)),)})
    assert candidate_audit(bad,momenta=(.4,))['status']=='physical_rejection'
    pole=Exchange(kind='scalar_self_energy',mass_GeV=10,intermediate_GeV=2,kappa_GeV=1,chi=(.001,.002),proton=(.003,.004),neutron=(.005,.006))
    c=card(exchanges=(pole,));assert candidate_audit(c,momenta=(.15,))['status']=='passed_finite_domain'
    with pytest.raises(ValueError):Exchange(kind='scalar_self_energy',mass_GeV=1,chi=(1,0),proton=(1,0),neutron=(1,0))


def test_transition_scalar_and_species_gates():
    c=card(delta_keV=350,blocks=(FBlock(direction=0),));assert candidate_audit(c)['status']=='passed_finite_domain';compile_nr(c)
    # The transition extension now validates the pseudoscalar target branch too.
    non_ss=card(delta_keV=350,blocks=(FBlock(direction=1),))
    assert candidate_audit(non_ss)['status']=='passed_finite_domain'
    compile_nr(non_ss)
    with pytest.raises(ValueError):card(species='Majorana',blocks=(FBlock(direction=0),))
    maj=card(species='Majorana',blocks=(FBlock(contact=term('AA')),))
    k=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.2,cos_theta=.3)
    np.testing.assert_allclose(maj.matrix(k),card(blocks=maj.blocks).matrix(k))


def test_velocity_integral_independent_adaptive_quadrature():
    h=Halo();points=np.array([0.,.0002,.0018,.0025,.003])
    values=velocity_moment(points,h)
    for v,result in zip(points,values):
        vmax=(h.vesc_kms+h.vlab_kms)/C_KMS
        reference=quad(lambda u:float(speed_pdf(np.array([u]),h)[0])*(u*u-v*v)/u,v,vmax,points=[(h.vesc_kms-h.vlab_kms)/C_KMS] if v<(h.vesc_kms-h.vlab_kms)/C_KMS else None,epsabs=1e-13)[0] if v<vmax else 0.
        assert result==pytest.approx(reference,rel=1e-7,abs=2e-13)


def test_ss_rate_regression_and_non_ss_interference():
    from dm_discovery.amplitude_observables import DensityAmplitude,recoil_rate as oldrate
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');energy=np.array([5.,10.,50.,248.,350.,600.])
    for delta in (0.,350.):
        c=card(delta_keV=delta,blocks=(FBlock(direction=0),))
        np.testing.assert_allclose(recoil_rate(c,energy,bank),oldrate(DensityAmplitude(form='polynomial',delta_keV=delta),energy),rtol=3e-10,atol=0)
    aa=FBlock(contact=term('AA'));pp=FBlock(contact=term('PP'),proton=const(10000),neutron=const(10000))
    a=recoil_rate(card(blocks=(aa,)),energy,bank);b=recoil_rate(card(blocks=(pp,)),energy,bank)
    together=recoil_rate(card(blocks=(aa,pp)),energy,bank)
    assert np.max(abs(together-a-b))>np.max(a)*1e-3
    assert np.all(together>=0)
    for name in ('VA','AV','TT'):
        assert np.all(recoil_rate(card(blocks=(FBlock(contact=term(name)),)),energy,bank)>0)


def test_response_independent_five_operator_reference_and_sign():
    from dm_discovery.nuclear_backend import amplitude_squared
    from dm_discovery.schemas import Term
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');e=np.array([5.,30.,248.]);W=bank.tables(129,e)
    from dm_discovery.external_o1 import nuclei
    ma=next(n['nuclear_mass_GeV'] for n in nuclei('Xe') if n['A']==129);q=np.sqrt(2*ma*e*1e-6)
    rng=np.random.default_rng(813);c=np.zeros((3,15,2));terms=[]
    for op in (1,4,6,10,11):
        cp,cn=rng.normal(size=2)*1e-8;c[:,op-1]=[cp,cn];terms.append(Term(operator='O'+str(op),proton=cp,neutron=cn))
    actual,a1=response_amplitudes(c,q,W,.5);reference=amplitude_squared(W[:,:3],q,.5,terms)
    np.testing.assert_allclose(actual,reference,rtol=1e-13);np.testing.assert_array_equal(a1,0)
    # Isolate the AFH Delta-Sigma cross response with nonzero diagonal positive background.
    c*=0;c[:,7]=[1e-8,2e-8];c[:,8]=[-3e-8,1e-8]
    got,_=response_amplitudes(c,q,W,.5);Wzero=W.copy();Wzero[:,7]=0;base,_=response_amplitudes(c,q,Wzero,.5)
    # Project c9 sign reverses into AFH, while c8 does not.
    iso8=np.stack([c[:,7,0]+c[:,7,1],c[:,7,0]-c[:,7,1]],axis=-1)
    iso9=-np.stack([c[:,8,0]+c[:,8,1],c[:,8,0]-c[:,8,1]],axis=-1)
    cross=-4*np.pi/2*(q/MN_GEV)**2/4*np.einsum('ei,eij,ej->e',iso8,W[:,7],iso9)
    np.testing.assert_allclose(got-base,cross,rtol=1e-12,atol=1e-32)


class ToyEvaluator:
    contract=dict(dataset_hash='toy',inference_tier='synthetic_test')
    def evaluate(self,c,out,penalty,ledger=None):
        reward=-1 if c.name=='mock_SP' else 2
        return dict(status='scored',reward=reward,likelihood_improvement=reward+1,complexity_penalty=1)


def test_feedback_mock_three_rounds_and_resume(tmp_path):
    root=tmp_path/'root';root.mkdir();(root/'src').mkdir();(root/'tests').mkdir()
    cfg=FSearchConfig(analysis_id='test',provider=ProviderConfig(kind='mock'),candidates_per_round=1)
    out=tmp_path/'run';result=run(root,cfg,out,evaluator=ToyEvaluator())
    assert result['counters']['mock_calls']==3 and result['counters']['external_api_calls']==0
    memory=json.loads((out/'memory.json').read_text())['memory'];cards=[r['card'] for r in memory['candidates']]
    assert cards[0]['blocks'][0]['direction']==1 and cards[1]['blocks'][0]['proton']['op']=='x' and cards[2]['mass_GeV']==1250
    journal=(out/'journal.jsonl').read_bytes();assert run(root,cfg,out,resume=True,evaluator=ToyEvaluator())==result
    assert (out/'journal.jsonl').read_bytes()==journal


def test_assistant_rounds_use_bound_memory(tmp_path):
    root=tmp_path/'root';root.mkdir();(root/'src').mkdir();(root/'tests').mkdir();out=tmp_path/'out'
    cfg=FSearchConfig(analysis_id='test',max_rounds=2);e=ToyEvaluator()
    assert run(root,cfg,out,evaluator=e)['status']=='awaiting_assistant_proposal'
    ctx=json.loads((out/'round_01/context.json').read_text());p=tmp_path/'p.json'
    p.write_text(FProposal(round=1,memory_hash=ctx['memory_hash'],strategy='Non-SS first',candidates=(card(blocks=(FBlock(direction=1),)),)).model_dump_json())
    assert run(root,cfg,out,resume=True,proposal_path=p,evaluator=e)['status']=='awaiting_assistant_proposal'
    ctx=json.loads((out/'round_02/context.json').read_text());assert ctx['memory']['candidates'][0]['result']['reward']==2
    p.write_text(FProposal(round=2,memory_hash=ctx['memory_hash'],strategy='Follow actual reward',candidates=(card(name='next',blocks=(FBlock(direction=4),)),)).model_dump_json())
    assert run(root,cfg,out,resume=True,proposal_path=p,evaluator=e)['status']=='completed'


def test_latest_background_and_gain_dependent_signal_regression(monkeypatch):
    from dm_discovery.f_lz_latest import latest_bank,signal_bank
    from dm_discovery.lz_ec_measured import normalized
    bank,inp,cfg,spec,contract=latest_bank(ROOT)
    assert 'width' not in cfg and cfg['gains']['g1']==[.110,.002]
    c=card(delta_keV=350,blocks=(FBlock(direction=0),));spin=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013')
    signal,audit,_=signal_bank(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',c,spin)
    # Preserve the strict historical kernel/derivative identity at its ORIGINAL
    # 0.5 keV integration. The refined integral need not equal a discretization
    # known to fail on newly opened narrow transition spectra.
    def historical_integral(card,bank,grid,acceptance):
        energy=np.arange(1.,700.25,.5);weights=np.full(len(energy),.5);weights[[0,-1]]*=.5
        rate,report=recoil_rate(card,energy,bank,return_audit=True)
        ix=np.minimum(np.searchsorted(grid,energy,side='right')-1,len(grid)-2);a=(energy-grid[ix])/(grid[ix+1]-grid[ix])
        agg=np.zeros(len(grid));np.add.at(agg,ix,weights*rate*(1-a));np.add.at(agg,ix+1,weights*rate*a)
        return agg,report,{}
    with monkeypatch.context() as context:
        context.setattr('dm_discovery.f_energy.integrated_weights',historical_integral)
        legacy,_,_=signal_bank(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',c,spin)
    i=bank['ordinary_keys'].index('r1_constant_delta350')
    for g in ([0.,0.],[.27,-.43],[1.11,-.73]):
        v,d=legacy.evaluate(g);old,od=bank['ordinary'].evaluate(g)
        vv,dd=normalized(v,d);oo,doo=normalized(old[i],od[:,i])
        np.testing.assert_allclose(vv,oo,rtol=1e-9,atol=1e-13)
        np.testing.assert_allclose(dd,doo,rtol=1e-7,atol=1e-12)
        new,dnew=signal.evaluate(g);nn,_=normalized(new,dnew)
        assert np.sum(abs(nn-oo))/2<1e-4  # predeclared integrated-shape tolerance


def test_failed_null_never_enters_reward_cache(tmp_path):
    from dm_discovery.f_lz_latest import LatestFEvaluator
    e=object.__new__(LatestFEvaluator);e.root=tmp_path;e.null=None;e.make=lambda:object()
    calls=[]
    def failed(model,fixed,warm):
        calls.append(warm)
        return dict(converged=False,evaluation=dict(parameters={'signal_strength':0.}))
    with pytest.raises(ArithmeticError,match='three'):e.validated_null(failed,tmp_path)
    assert e.null is None and len(calls)==3
    def good(model,fixed,warm):return dict(converged=True,evaluation=dict(parameters={'signal_strength':0.},nll=3.))
    assert e.validated_null(good,tmp_path)['converged']
    e.null={'converged':False}
    with pytest.raises(ArithmeticError,match='Invalid cached'):e.validated_null(good,tmp_path)
