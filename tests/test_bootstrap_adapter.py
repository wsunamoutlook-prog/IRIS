from pathlib import Path
import numpy as np
import pytest
from dm_discovery.bootstrap_adapter import (REGISTERED, NuclearChannel, from_native,
    roundtrip_audit, UnsupportedAdapter, BootstrapNuclearEvaluator)
from dm_discovery.bootstrap_f import CoupledContact, HermitianTwoState, PairCut
from dm_discovery.f_grammar import FCandidate,FBlock,Expression,Exchange
from dm_discovery.f_matching import term,compile_nr,matching_audit
from dm_discovery.physics import MN_GEV
from dm_discovery.amplitude_space import ElasticPoint,ContactTerm
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.bootstrap_unitarity import coupled_partials
from dm_discovery.amplitude_numerics import NumericalAmplitudeError
from dm_discovery.unitarity_gate import audit,UnitarityPolicy,GateFailure,enforce
from dm_discovery.unified_schema import UnifiedCandidate,UnifiedConfig
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.bootstrap_search import propose,distribution
from benchmarks.bootstrap_reference_20261023 import contact,scalar_born


def const(v):return Expression(op='constant',value=v)


def make(name='AA',delta=0.,mass=1000.,pole=False):
    e=Expression(op='add',args=(const(.3),Expression(op='multiply',args=(const(-.27),Expression(op='x')))))
    return FCandidate(name='adapter_control',mass_GeV=mass,delta_keV=delta,reference_GeV=.25,max_degree=1,
        blocks=(FBlock(contact=term(name),proton=e,neutron=const(-.4)),),
        exchanges=(Exchange(kind='scalar',mass_GeV=.7,chi=(.0002,-.0003),
                            proton=(.0005,.0002),neutron=(-.0001,.0006)),) if pole else ())


@pytest.mark.parametrize('name',REGISTERED)
@pytest.mark.parametrize('delta',[0.,100.,-350.])
def test_adapter_complete_spin_and_independent_reference(name,delta):
    card=make(name,delta,pole=True);ch=from_native(card);back=ch.native()
    assert roundtrip_audit(card)['status']=='passed_adapter_identity'
    channels=[(0,0)] if not delta else [(0,1),(1,0)]
    for i,j in channels:
        m=ch.construction;p=m.point(max(m.masses_GeV)+MN_GEV+.12,-.37,i,j)
        for n in ('proton','neutron'):
            expected=sum(w*contact(t,p) for w,t in m.pieces(p,n,i,j))
            np.testing.assert_allclose(m.matrix(p,n,i,j),expected,rtol=2e-10,atol=1e-18)
            np.testing.assert_allclose(back.matrix(p,n),expected,rtol=2e-10,atol=1e-18)
            np.testing.assert_allclose(card.matrix(p,n),expected,rtol=2e-10,atol=1e-18)
    old,_=compile_nr(card);new,_=compile_nr(back)
    np.testing.assert_allclose(old(-np.array([.005,.05,.2,.45])**2),
                               new(-np.array([.005,.05,.2,.45])**2),rtol=2e-8,atol=1e-23)


@pytest.mark.parametrize('mass',[1.,50.,100000.])
def test_mass_endpoints_threshold_and_t_sign(mass):
    card=make('AA',0,mass);m=from_native(card).construction
    for p,z in [(0.,1.),(.1,1.),(.1,-1.),(.15,.2)]:
        point=ElasticPoint(m_chi=mass,m_target=MN_GEV,momentum=p,cos_theta=z)
        for n in ('proton','neutron'):
            np.testing.assert_allclose(m.matrix(point,n),card.matrix(point,n),rtol=2e-10,atol=1e-18)


@pytest.mark.parametrize('name,expected',[
    ('SS',{1:1}),('SP',{10:-1}),('PS',{11:MN_GEV/1000}),('PP',{6:MN_GEV/1000}),
    ('VV',{1:1}),('VA',{7:-2,9:-2*MN_GEV/1000}),('AV',{8:2,9:-2}),('AA',{4:-4}),('TT',{4:8})])
def test_adapter_against_declared_analytic_leading_match(name,expected):
    # Independent leading Pauli coefficients in the documented q-into-N convention.
    c=FCandidate(name='analytic',mass_GeV=1000,blocks=(FBlock(contact=term(name)),))
    fn,_=compile_nr(from_native(c).native());actual=fn([-.01])[0,:,0]/c.coefficient_GeV_minus2
    target=np.zeros(15)
    for op,v in expected.items():target[op-1]=v
    np.testing.assert_allclose(actual,target,rtol=2e-8,atol=1e-12)


def test_reject_extra_channels_complex_dressing_loop_and_tensor():
    channel=from_native(make())
    base=channel.construction
    for h in (HermitianTwoState(diagonal_1=1,diagonal_2=.01),
              HermitianTwoState(diagonal_1=1,transition_real=.01),
              HermitianTwoState(diagonal_1=1,transition_imag=.01)):
        c=base.contacts[0].model_copy(update={'proton':h})
        with pytest.raises(UnsupportedAdapter):NuclearChannel(construction=base.model_copy(update={'contacts':(c,)}),mode='elastic')
    for tensor in (term('AA').model_copy(update={'s_power':1}),
                   term('AA').model_copy(update={'t_power':2}),
                   ContactTerm(left='T',right='T',epsilon=(0,1,2,3))):
        c=base.contacts[0].model_copy(update={'tensor':tensor})
        with pytest.raises(UnsupportedAdapter):NuclearChannel(construction=base.model_copy(update={'contacts':(c,)}),mode='elastic')
    ch=from_native(make(pole=True));p=ch.construction.poles[0].model_copy(update={'pair_cut':PairCut(mass_x_GeV=1,mass_y_GeV=2,kappa_GeV=.2)})
    with pytest.raises(UnsupportedAdapter,match='loop'):
        NuclearChannel(construction=ch.construction.model_copy(update={'poles':(p,)}),mode='elastic')
    with pytest.raises(UnsupportedAdapter):
        from_native(FCandidate(name='chart',blocks=(FBlock(direction=0),)))
    with pytest.raises(ValueError):channel.model_copy(update={'delta_keV':1}).native()


def test_cancellation_is_not_silently_promoted_to_an_o1_signal():
    c=FCandidate(name='cancellation',blocks=(FBlock(contact=term('SS')),
        FBlock(contact=term('VV'),proton=const(-1),neutron=const(-1))))
    c=from_native(c).native();fn,_=compile_nr(c)
    with pytest.raises(NumericalAmplitudeError,match='cancellation'):matching_audit(c,fn)
    z=FCandidate(name='zero',blocks=(FBlock(contact=term('SS')),FBlock(contact=term('SS'),proton=const(-1),neutron=const(-1))))
    assert not from_native(z).construction.contacts
    with pytest.raises(UnsupportedAdapter,match='null'):from_native(z).native()


def test_minimal_coupled_norm_and_hard_gate_unchanged():
    c=make('SP',-100.);ch=from_native(c);w=c.mass_GeV+MN_GEV+.06
    a,states=coupled_partials(ch.construction,w,jmax=4,order=32)
    assert tuple(states)==(0,1)
    direct=max(np.linalg.norm(x,2) for x in a)
    policy=UnitarityPolicy(energies_GeV=(.06,),geometric_midpoints=False)
    gate=audit(c,'fermion',policy)
    np.testing.assert_allclose(gate['largest'],direct,rtol=2e-8,atol=1e-18)
    with pytest.raises(GateFailure):enforce(gate,2/direct,policy)


def test_mixed_proposals_de_points_preserve_constraints_and_quota():
    memory=[]
    for r in range(1,9):
        c,a=propose('correlated',r,memory)
        if c:
            x,bounds=c.optimizer_coordinates();rng=np.random.default_rng(r)
            for values in (x,rng.uniform(np.array(bounds)[:,0],np.array(bounds)[:,1])):
                actual=c.at(values);assert roundtrip_audit(actual)['status']=='passed_adapter_identity'
            # Synthetic reward used only to check policy learning, not physics.
            memory.append(dict(draw=a,best=dict(status='scored',reward=float(r))))
    assert sum(r['draw']['uniform'] for r in memory)>=len(memory)/4
    p,u=distribution('correlated',memory,6);assert not u and np.any(p!=.5)
    p,u=distribution('correlated',memory,9);assert u and np.all(p==.5)
    for r in (4,8):
        a,_=propose('correlated',r,[]);b,_=propose('indexed',r,[])
        assert a.identity==b.identity  # exact common physical and DE controls


def test_adapter_unsupported_does_not_call_likelihood(tmp_path,monkeypatch):
    config=UnifiedConfig(analysis_id='adapter_test');root=Path(__file__).resolve().parents[1]
    ev=BootstrapNuclearEvaluator(root,config,WorkLedger(tmp_path,config))
    monkeypatch.setattr(ev,'ensure_null',lambda:pytest.fail('Unsupported card reached likelihood'))
    c=FCandidate(name='chart',blocks=(FBlock(direction=0),))
    item=UnifiedCandidate(id='chart',family='fermion',amplitude_json=c.model_dump_json(),rationale='negative control')
    result=ev.evaluate(item,c)
    assert result['status']=='unsupported_physics' and result['q'] is None and result['reward'] is None
