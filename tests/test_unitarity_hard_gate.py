"""Finite-domain physics gates and feedback, not experimental calibration."""
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
from dm_discovery.unitarity_gate import (UnitarityPolicy,GateFailure,audit,enforce,
    coupled_matrix,_project,channel_contract)
from dm_discovery.unified_schema import FAMILIES,UnifiedConfig,UnifiedCandidate
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_agent import optimize,failure_memory,run
from dm_discovery.unified_provider import UnifiedMockProvider

ROOT=Path(__file__).resolve().parents[1]


def saved(spin):
    b=json.loads((ROOT/'benchmarks/mass_profile_20261018/delivery/summary.json').read_text())['best'][spin]
    return b,FAMILIES[b['family']].model_validate(b['card'])


def test_coupled_eigenvalues_equal_singular_values_with_complex_inverse():
    B=np.array([[.3,.2j],[-.1+.07j,.4]],complex)
    H=coupled_matrix(B,B.conj().T)
    singular=np.linalg.svd(B,compute_uv=False)
    assert np.allclose(np.linalg.eigvalsh(H),np.sort(np.r_[-singular,singular]),atol=2e-16)
    assert np.array_equal(H[:2,2:],B.conj().T)
    # Nonzero diagonal physics cannot be inferred by this minimal completion.
    assert not np.any(H[:2,:2]) and not np.any(H[2:,2:])


def test_projection_independent_constant_J_zero_helicity_normalization():
    from dm_discovery.partial_waves import _rotation
    from dm_discovery.physics import MN_GEV
    C=3.25;m=100.;w=m+MN_GEV+.2
    hel=np.zeros((4,4));hel[0,0]=C
    incoming=np.kron(np.eye(2),_rotation(np.pi))
    def matrix(k):
        theta=np.arccos(k.cos_theta)
        outgoing=np.kron(_rotation(theta),_rotation(theta)@_rotation(np.pi))
        return outgoing@hel@incoming.conj().T
    a,beta,_=_project(matrix,'fermion',m,m,w,4,64)
    assert a[0,0,0]==pytest.approx(beta*C/(16*np.pi),rel=2e-14)
    a[0,0,0]=0
    assert np.max(abs(a))<1e-16


@pytest.mark.parametrize('spin',['s0','s05','s1'])
def test_saved_winner_passes_old_point_fails_new_endpoint(spin):
    b,c=saved(spin)
    wave=audit(c,b['family'],UnitarityPolicy(energies_GeV=(.1,.5),geometric_midpoints=False))
    old=max(r['bound'] for r in wave['points'] if r['kinetic_GeV']==.1)*b['amplitude_scale']
    assert old==pytest.approx(b['fitted_partial_wave'],rel=2e-12)
    assert wave['largest']*b['amplitude_scale']==pytest.approx(.503611,rel=2e-6)
    assert wave['channels']['diagonal_tree_amplitudes']=='explicitly_zero_by_run_hypothesis'
    with pytest.raises(GateFailure) as exc:enforce(wave,b['amplitude_scale'])
    assert exc.value.status=='physical_rejection'
    f=exc.value.feedback
    assert f['witness']['kinetic_GeV']==.5 and f['witness']['nucleon']=='neutron'
    assert f['measured_norm']>.5 and f['limit']==.5
    assert enforce(wave,b['amplitude_scale']*.9)['status']=='passed_tested_hard_gate'


@pytest.mark.parametrize('spin',['s0','s05','s1'])
@pytest.mark.parametrize('delta',[0.,-300.])
def test_elastic_and_exothermic_channel_scope(spin,delta):
    b,c=saved(spin);d=c.model_dump(mode='json');d['delta_keV']=delta
    if delta==0:
        if spin!='s05':d['species']='complex_elastic'
        blocks=d.get('terms',d.get('blocks'))
        for block in blocks:block['neutron_imag']={'op':'constant','value':0.,'args':[],'power':None}
    c=type(c).model_validate(d)
    wave=audit(c,b['family'],UnitarityPolicy(energies_GeV=(.01,),geometric_midpoints=False))
    assert wave['largest']>0 and wave['channels']['dark_states']==(1 if delta==0 else 2)
    assert all(x['hermiticity']<2e-8 for x in wave['points'])


def test_fixed_particle_stops_before_likelihood(monkeypatch):
    b,c=saved('s0');c=c.model_copy(update={'coefficient_GeV_minus2':c.coefficient_GeV_minus2*b['amplitude_scale']})
    item=UnifiedCandidate(id='fixed_fail',family='scalar',amplitude_json=c.model_dump_json(),rationale='regression',normalization='fixed_particle')
    e=object.__new__(UnifiedEvaluator);e.config=UnifiedConfig(analysis_id='test')
    e.ensure_null=lambda:pytest.fail('Physical rejection reached likelihood')
    monkeypatch.setattr('dm_discovery.unified_evaluator.audits',lambda *a:({},dict(largest=.6,worst={'nucleon':'neutron','kinetic_GeV':.5})))
    with pytest.raises(GateFailure) as exc:e._evaluate(item,c)
    assert exc.value.status=='physical_rejection'


@pytest.mark.parametrize('exception,status',[
    (GateFailure('physical_rejection','partial_wave_bound','too large',measured_norm=.8,limit=.5),'physical_rejection'),
    (ArithmeticError('unresolved cancellation'),'numerical_unresolved'),
    (NotImplementedError('missing channel'),'unsupported_physics'),
    (ValueError('unknown domain'),'unsupported_physics')])
def test_failure_classes_are_durable_and_unscored(tmp_path,exception,status):
    b,c=saved('s0');item=UnifiedCandidate(id='fail',family='scalar',amplitude_json=c.model_dump_json(),rationale='regression')
    e=object.__new__(UnifiedEvaluator);e.config=UnifiedConfig(analysis_id='fail');e.ledger=WorkLedger(tmp_path,e.config);e.contract={}
    def fail(*args):raise exception
    e._evaluate=fail
    row=e.evaluate(item,c)
    assert row['status']==status and row['reward'] is None and row['q'] is None
    before=e.ledger.counters();assert e.evaluate(item,c)==row
    assert before==e.ledger.counters()


def test_numerical_failure_never_becomes_physical_rejection(monkeypatch):
    b,c=saved('s0')
    monkeypatch.setattr('dm_discovery.unitarity_gate._reconstruction',lambda *a:1.)
    with pytest.raises(GateFailure) as exc:audit(c,'scalar',UnitarityPolicy(energies_GeV=(.01,),geometric_midpoints=False))
    assert exc.value.status=='numerical_unresolved'
    assert len(exc.value.feedback['attempts'])==3


def test_policy_validation_midpoints_and_distinct_failure_memory():
    p=UnitarityPolicy();assert len(p.nodes)==21 and p.nodes[0]==1e-5 and p.nodes[-1]==.5
    with pytest.raises(ValueError):UnitarityPolicy(channels='all_unknown_channels')
    with pytest.raises(ValueError):UnitarityPolicy(energies_GeV=(.5,.1))
    rows=[dict(status='numerical_unresolved',failure={'code':'integration'})]*10
    rows += [dict(status='physical_rejection',failure={'code':'bound','witness':{'nucleon':'neutron'}})]
    assert len(failure_memory(rows))==2


@pytest.mark.parametrize('spin,dimension',[('s0',4),('s1',12)])
def test_mass_degenerate_distinct_species_keep_inverse_channel(spin,dimension):
    b,c=saved(spin)
    d=c.model_dump(mode='json');d.update(delta_keV=0.,species='complex_transition')
    c=type(c).model_validate(d)
    # The saved neutron coefficient includes a nonzero imaginary transition
    # phase. Its inverse, not itself, must be compared to the adjoint.
    wave=audit(c,b['family'],UnitarityPolicy(energies_GeV=(.01,),geometric_midpoints=False))
    assert wave['channels']['dark_states']==2
    assert all(r['channel_dimension']==dimension for r in wave['points'])
    assert all(r['hermiticity']<2e-8 and r['reverse_reconstruction']<2e-7 for r in wave['points'])
    assert enforce(wave)['status']=='passed_tested_hard_gate'


def test_reverse_reconstruction_failure_is_numerical(monkeypatch):
    b,c=saved('s0');calls=[]
    def unresolved_reverse(*args):
        calls.append(None)
        # The reverse is reconstructed before the forward at each refinement.
        return 1. if len(calls)%2 else 0.
    monkeypatch.setattr('dm_discovery.unitarity_gate._reconstruction',unresolved_reverse)
    with pytest.raises(GateFailure) as exc:
        audit(c,'scalar',UnitarityPolicy(energies_GeV=(.01,),geometric_midpoints=False))
    assert exc.value.status=='numerical_unresolved'
    assert len(exc.value.feedback['attempts'])==3
    assert exc.value.feedback['attempts'][-1]['reverse_reconstruction']==1.


def test_numerical_codes_cannot_crowd_physical_witness_out_of_memory():
    rows=[dict(status='numerical_unresolved',failure={'code':f'numeric_{i}'}) for i in range(8)]
    rows.append(dict(status='physical_rejection',failure={'code':'bound'}))
    kept=failure_memory(rows,limit=6)
    assert kept[0]['status']=='physical_rejection' and len(kept)==6


def test_json_config_round_trip_keeps_scientific_notation_numeric(tmp_path):
    from dm_discovery.cli import load_config_file
    c=UnifiedConfig(analysis_id='json_roundtrip');p=tmp_path/'config.json'
    p.write_text(c.model_dump_json(indent=2))
    loaded=load_config_file(p)
    assert isinstance(loaded['unitarity']['comparison_rtol'],float)
    assert UnifiedConfig.model_validate(loaded)==c


def test_cannot_relabel_old_wave_as_new_domain():
    from dm_discovery.schemas import digest
    old=UnitarityPolicy(energies_GeV=(.01,.1),geometric_midpoints=False)
    wave=dict(largest=.01,policy=old.model_dump(mode='json'),policy_hash=digest(old.model_dump(mode='json')))
    assert enforce(wave)['status']=='passed_tested_hard_gate'
    with pytest.raises(GateFailure) as exc:enforce(wave,policy=UnitarityPolicy())
    assert exc.value.feedback['code']=='unitarity_policy_mismatch'


def test_failed_candidate_cannot_win_even_with_spurious_high_reward(tmp_path):
    b,c=saved('s0');item=UnifiedCandidate(id='invalid',family='scalar',amplitude_json=c.model_dump_json(),rationale='regression')
    cfg=UnifiedConfig(analysis_id='invalid');ledger=WorkLedger(tmp_path,cfg)
    class Evaluator:
        def evaluate(self,*a):return dict(status='physical_rejection',reward=1e99,q=1e99)
    r=optimize(item,cfg,ledger,Evaluator(),1)
    assert r['best'] is None and r['scored']==0 and len(r['failures'])==1


def test_profile_interval_is_hard_and_bad_final_normalization_is_rejected(monkeypatch):
    b,c=saved('s0');item=UnifiedCandidate(id='profile',family='scalar',amplitude_json=c.model_dump_json(),rationale='regression')
    e=object.__new__(UnifiedEvaluator);e.config=UnifiedConfig(analysis_id='test')
    e.feedback=lambda *args: {}  # Isolate the hard-gate fixture from count diagnostics.
    e.ensure_null=lambda:dict(evaluation=dict(nll=10.,parameters={}))
    e.load_forward=lambda:None
    e.forwards={'scalar':lambda c:(None,dict(reference_selected_count=4.),None)}
    class Engine:
        upper=np.array([100.]);index={'signal_strength':0};likelihood_hash='fixture'
    e.exp=SimpleNamespace(make=lambda *a:Engine())
    monkeypatch.setattr('dm_discovery.unified_evaluator.audits',lambda *a:({},dict(largest=2.)))
    def profile(engine,fixed,warm,label):
        assert engine.upper[0]==pytest.approx(.25)
        return dict(converged=True,evaluation=dict(nll=9.,parameters=dict(signal_strength=.25)))
    e.profile=profile
    row=e._evaluate(item,c)
    assert row['fitted_partial_wave']==.5 and row['normalization_cap']['active']
    assert row['unitarity_summary']['status']=='passed_tested_hard_gate'
    e.profile=lambda *a:dict(converged=True,evaluation=dict(nll=0.,parameters=dict(signal_strength=4.)))
    with pytest.raises(GateFailure):e._evaluate(item,c)


def test_failure_witness_reaches_next_graph_context_and_resume(tmp_path):
    root=tmp_path/'root';(root/'src').mkdir(parents=True);(root/'src'/'fixture.py').write_text('x=1\n')
    out=tmp_path/'run'
    class Fixture:
        def __init__(self,root,config,ledger):self.contract={'inference_tier':'synthetic_test'}
        def evaluate(self,item,card):return dict(status='physical_rejection',reward=None,q=None,failure_class='physical_rejection',
            reason='fixture bound',failure={'code':'partial_wave_bound','witness':{'kinetic_GeV':.5,'nucleon':'neutron'},'measured_norm':.6,'limit':.5})
    class Provider(UnifiedMockProvider):
        def propose(self,ctx):
            if ctx['round']==2:
                f=ctx['memory'][0]['failures'][0]['failure']
                assert f['witness']['kinetic_GeV']==.5 and f['measured_norm']==.6
                assert ctx['reward']['unitarity_policy']['energies_GeV'][-1]==.5
            return super().propose(ctx)
    cfg=UnifiedConfig(analysis_id='feedback',max_rounds=2,de_generations=0)
    a=run(root,cfg,out,evaluator_factory=Fixture,provider=Provider(),pause_after_round=True)
    assert a['status']=='paused'
    b=run(root,cfg,out,resume=True,evaluator_factory=Fixture,provider=Provider())
    assert b['status']=='completed' and b['rounds_completed']==2
    assert b['memory'][1]['outcome_counts']=={'physical_rejection':5}
    again=run(root,cfg,out,resume=True,evaluator_factory=Fixture,provider=Provider())
    assert again['counters']==b['counters']
    changed=cfg.model_copy(update={'unitarity':UnitarityPolicy(energies_GeV=(.01,.1))})
    with pytest.raises(ValueError,match='contract mismatch'):run(root,changed,out,resume=True,evaluator_factory=Fixture,provider=Provider())
