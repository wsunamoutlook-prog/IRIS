"""Independent microscopic checks and A/C accounting; no external API calls."""
import copy
import json
from pathlib import Path
import numpy as np
import pytest
from dm_discovery.sm_amplitudes import (elastic_endpoint,neutrino_vector_amplitude,
    neutrino_vector_squared,neutrino_vector_dsigma,neutron_squared,compton_kernel,
    neutrino_electron_kernel,helm_amplitude,ME,ALPHA)
from dm_discovery.sm_processes import ProcessCard,neutrino_rate,input_contract,CAPABILITIES
from dm_discovery.sm_competition import Choice,wrap,unwrap,envelope_schema,add_context
from dm_discovery.physics import GEV2_CM2,helm_squared
from dm_discovery.neutron_elastic import load_natural,MN_MEV
from dm_discovery.atmospheric_neutrino import load_dune,recoil_rate,GF,SIN2W

ROOT=Path(__file__).resolve().parents[1]


def process_reply(ctx,channel='neutron_xe_elastic'):
    raw=wrap(ctx,None,kind='sm_process',focus=CAPABILITIES[channel]['focus'])
    raw['explanation']['process']=dict(channel=channel,
        energies_MeV=[8.,14.] if channel=='neutron_xe_elastic' else [],
        weights=[.3,.7] if channel=='neutron_xe_elastic' else [])
    return raw


@pytest.mark.parametrize('energy',[.01,.05,.2,1.,10.])
@pytest.mark.parametrize('fraction',[0.,.1,.9,1.])
def test_complex_current_analytic_contraction_exact_phase_space(energy,fraction):
    mass,qw=122.,72.;t=elastic_endpoint(energy,mass)*fraction
    ff=float(helm_amplitude(np.sqrt(2*mass*t),131))
    calculated=abs(neutrino_vector_amplitude(energy,t,mass,qw,ff))**2
    analytic=neutrino_vector_squared(energy,t,mass,qw,ff)
    assert calculated==pytest.approx(analytic,rel=2e-13,abs=1e-28)
    expected=GF**2*mass*qw**2/(4*np.pi)*(1-fraction)*ff**2
    assert neutrino_vector_dsigma(energy,t,mass,qw,ff)==pytest.approx(expected,rel=2e-13,abs=1e-28)
    with pytest.raises(ValueError):neutrino_vector_amplitude(energy,elastic_endpoint(energy,mass)*1.01,mass,qw)


def test_helm_sign_and_existing_charge_rate():
    q=np.linspace(0,.5,1000);f=helm_amplitude(q,131)
    assert f[0]==1 and np.any(f<0)
    np.testing.assert_allclose(f*f,helm_squared(q,131),rtol=1e-13,atol=1e-30)
    flux=load_dune(ROOT/'data/atmospheric_neutrino_20261015/dune_with_muon_solmin.d')
    r=np.geomspace(1,700,30)
    np.testing.assert_allclose(neutrino_rate(flux,r),recoil_rate(flux,r),rtol=2e-13,atol=1e-30)
    assert len(input_contract(ROOT)['files'])==10
    for invalid in ([-1.],[np.nan],[[1.]]):
        with pytest.raises(ValueError):neutrino_rate(flux,invalid)


@pytest.mark.parametrize('k',[.5,2.,8.,14.,20.])
def test_real_endf_m_squared_integrates_to_archived_total(k):
    nodes,weights=np.polynomial.legendre.leggauss(128)
    for e in load_natural(ROOT/'data/sm_alternatives_20261015'):
        end=e.endpoint(k);t=(nodes+1)*end/2
        m=e.awr*MN_MEV/1000;mn=MN_MEV/1000;en=k/1000
        # Independent integral over invariant t with d sigma/dt=M2/(16 pi lambda).
        lam=4*m*m*en*(en+2*mn)
        integral=sum(weights*neutron_squared(e,k,t))*m*end*1e-6/(16*np.pi*lam)
        assert integral*GEV2_CM2/1e-24==pytest.approx(e.sigma(k),rel=1e-10)
        with pytest.raises(ValueError):neutron_squared(e,.1,t)


def test_compton_thomson_limit_and_energy_conservation():
    x,w=np.polynomial.legendre.leggauss(80)
    rows=[compton_kernel(1e-12,c) for c in x]
    sigma=2*np.pi*sum(wi*r['dsigma_dOmega_GeV_minus2'] for wi,r in zip(w,rows))
    assert sigma==pytest.approx(8*np.pi/3*(ALPHA/ME)**2,rel=1e-8)
    for energy in [1e-5,.001,.1]:
        for cos in [-1.,0.,1.]:
            r=compton_kernel(energy,cos)
            assert r['outgoing_energy_GeV']+r['electron_recoil_GeV']==pytest.approx(energy)
            assert 1/r['outgoing_energy_GeV']-1/energy==pytest.approx((1-cos)/ME,abs=1e-10)


@pytest.mark.parametrize('flavor',['e','mu','tau'])
@pytest.mark.parametrize('anti',[False,True])
def test_neutrino_e_analytic_integral(flavor,anti):
    energy=.03;end=float(elastic_endpoint(energy,ME));x,w=np.polynomial.legendre.leggauss(64)
    numerical=sum(wi*neutrino_electron_kernel(energy,(xi+1)*end/2,flavor,anti)['dsigma_dT_GeV_minus3'] for xi,wi in zip(x,w))*end/2
    gl=SIN2W+(.5 if flavor=='e' else -.5);gr=SIN2W
    if anti:gl,gr=gr,gl
    expected=2*GF**2*ME/np.pi*(gl**2*end+gr**2*(end-end**2/energy+end**3/(3*energy**2))-gl*gr*ME*end**2/(2*energy**2))
    assert numerical==pytest.approx(expected,rel=1e-13)


def test_invalid_sm_cards_and_no_invented_missing_physics():
    for energies,weights in [([.1],[1]),([21],[1]),([2,1],[.5,.5]),([1,1],[.5,.5]),([1,2],[.8,.8]),([1],[np.nan])]:
        with pytest.raises(ValueError):ProcessCard(channel='neutron_xe_elastic',energies_MeV=energies,weights=weights)
    raw=process_reply(dict(round=1,memory_hash='a'*64))
    for field,value in [('focus','AC'),('scenario','joint_SM'),('kind','background_only')]:
        bad=copy.deepcopy(raw);bad['explanation'][field]=value
        with pytest.raises(ValueError):unwrap(bad,dict(round=1,memory_hash='a'*64))


@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('channel',list(CAPABILITIES))
def test_actual_process_wire(tmp_path,arm,channel):
    from cluster import a_agent_structure as A,c_agent_structure as C
    from cluster.joint_sonnet import SonnetProvider,MODEL
    from dm_discovery.agent_structure import response_schema
    from dm_discovery.three_spin_policy import catalog
    runner=A if arm=='A' else C;cfg=runner.config(2,1,sm_competition=True)
    ctx=runner.context_factory('54')(cfg,1,catalog(),[],tmp_path,{})
    expected=process_reply(ctx,channel);sent=[]
    def transport(path,key,payload):
        sent.append(payload)
        schema=payload['output_config']['format']['schema']
        def check_refs(value):
            if isinstance(value,dict):
                if '$ref' in value:
                    assert value['$ref'].startswith('#/$defs/')
                    assert value['$ref'].split('/')[-1] in schema['$defs']
                for child in value.values():check_refs(child)
            elif isinstance(value,list):
                for child in value:check_refs(child)
        check_refs(schema)
        assert schema['properties']['explanation']['properties']['process']['anyOf'][0]['$ref']=='#/$defs/ProcessCard'
        Choice.model_validate(expected['explanation'])
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(expected))])
    result=SonnetProvider('offline-placeholder',arm=arm,transport=transport).propose(ctx,envelope_schema(response_schema()))
    assert not result.get('format_error') and not result.get('provider_failure'),result
    assert json.loads(result['text'])==expected
    assert len(sent[0]['messages'][0]['content'].encode())<300000


@pytest.mark.parametrize('arm',['A','C'])
def test_sm_process_graph_repeated_card_cache_and_resume(tmp_path,arm):
    from cluster import a_agent_structure as A,c_agent_structure as C
    class Provider:
        offline=True
        def __init__(self):self.calls=[]
        def propose(self,ctx,schema):
            self.calls.append(ctx['round'])
            return dict(text=json.dumps(process_reply(ctx,'gamma_e_compton' if ctx['round']==3 else 'neutron_xe_elastic')))
    p=Provider();runner=A if arm=='A' else C;out=tmp_path/arm
    kwargs=dict(rounds=3,workers=1,provider=p,sm_competition=True,coverage_detail='54')
    s=runner.run(ROOT,out,**kwargs)
    assert s['point_evaluations']==3 and s['sm_competition']['process_point_attempts']==3
    assert s['sm_competition']['completed_dm_batches']==0 and s['best_q'] is None
    entries=[json.loads(l) for l in (out/'work.jsonl').read_text().splitlines()]
    assert sum(e['event']=='reserved' and e['kind']=='physics' for e in entries)==2
    row=json.loads((out/'rounds/0003.json').read_text());assert row['sm_result']['status']=='not_evaluable'
    ctx=json.loads((out/'contexts/0003.json').read_text())
    assert ctx['agent_structure']['completed_cells']==0
    assert len(ctx['sm_competition']['recent_process_fits'])==2
    before=(out/'work.jsonl').read_bytes()
    runner.run(ROOT,out,resume=True,**kwargs)
    assert before==(out/'work.jsonl').read_bytes() and p.calls==[1,2,3]


@pytest.mark.parametrize('channel',['neutron_xe_elastic','neutrino_xe_vector'])
def test_component_replacement_and_unchanged_controls(channel):
    from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
    from dm_discovery.unified_schema import UnifiedConfig
    from dm_discovery.sm_competition_evaluator import process_engine,diagnostics
    e=ThreeSpinEvaluator(ROOT,UnifiedConfig(analysis_id='SM_process_fixture',detector_response='eft2024_moments'),None)
    card=Choice.model_validate(process_reply(dict(round=1,memory_hash='a'*64),channel)['explanation']).process
    ref=e.exp.make(e.dummy,'neutron_tagged');engine=process_engine(e.exp,e.dummy,card,e.dummy)
    np.testing.assert_array_equal(ref.counts,engine.counts)
    np.testing.assert_array_equal(ref.cov,engine.cov)
    assert ref.spec.auxiliary==engine.spec.auxiliary and ref.dataset_hash==engine.dataset_hash
    x=engine.initial.copy();x[engine.index['signal_strength']]=0;x[engine.index['neutron_total']]=0
    diag=diagnostics(engine,dict(evaluation=engine.evaluate(x)))
    assert {s:v['observed'] for s,v in diag['samples'].items()}==dict(science=1710,prompt=66,delayed=55,AC_UDT=3,MSSI_disjoint=25)
    components=engine.prediction(x)[2]
    assert 'neutron' not in components
    assert len([k for k in components if k.startswith('neutron_')])==(1 if channel=='neutron_xe_elastic' else 9)
    assert len([k for k in components if k.startswith('atmospheric_band_')])==1
    for n in ('gain1_z','gain2_z','lambda_PN','lambda_DN'):
        j=engine.index[n];lo=x.copy();hi=x.copy();lo[j]-=1e-5;hi[j]+=1e-5
        fd=(engine._compute(hi)[0]-engine._compute(lo)[0])/2e-5
        assert fd==pytest.approx(engine.evaluate(x)['gradient'][j],rel=3e-5,abs=2e-4)


def test_real_compiler_integrals_no_ER_on_NR_response():
    from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
    from dm_discovery.unified_schema import UnifiedConfig
    from dm_discovery.sm_processes import ProcessCompiler
    from dm_discovery.neutron_elastic import response_weights
    from dm_discovery.atmospheric_neutrino import integrated_weights
    e=ThreeSpinEvaluator(ROOT,UnifiedConfig(analysis_id='SM_compiler_fixture',detector_response='eft2024_moments'),None)
    e.load_forward();f=e.forwards['scalar'];compiler=ProcessCompiler(ROOT,f)
    cards=[ProcessCard(channel='neutron_xe_elastic',energies_MeV=[8.,14.],weights=[.3,.7]),
           ProcessCard(channel='neutrino_xe_vector')]
    refs=[sum(w*response_weights(compiler.neutrons,k,f.grid,order=32) for k,w in zip([8.,14.],[.3,.7])),
          integrated_weights(compiler.flux,f.grid,order=16)]
    for card,reference in zip(cards,refs):
        tensor,audit,weights=compiler.compile(card)
        np.testing.assert_allclose(weights,reference,rtol=2e-11,atol=1e-30)
        assert audit['quadrature'][-1]['selected_relative_l1']<1e-5
        assert audit['raw_selected_integral']==pytest.approx(weights@f.acceptance,rel=1e-12)
        shape,_=tensor.evaluate([0.,0.]);assert shape.sum()==pytest.approx(1.,rel=1e-12)
        assert audit['source_transport_certified'] is False
    for channel in ['gamma_e_compton','neutrino_e_elastic']:
        with pytest.raises(NotImplementedError):compiler.compile(ProcessCard(channel=channel))


def test_numerical_failure_is_cached_unscored_and_not_excluded(tmp_path,monkeypatch):
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    from dm_discovery.unified_schema import UnifiedConfig
    from dm_discovery.joint_search import JointLedger
    from types import SimpleNamespace
    cfg=UnifiedConfig(analysis_id='SM_failure_fixture');ledger=JointLedger(tmp_path,cfg)
    e=object.__new__(SMCompetitionEvaluator);e.ledger=ledger;e.contract={'dataset_hash':'fixture'}
    calls=[]
    def fail(card):
        calls.append(card);raise ArithmeticError('Synthetic quadrature failure')
    e._sm_compiler=SimpleNamespace(compile=fail)
    monkeypatch.setattr(e,'load_forward',lambda:None)
    choice=Choice.model_validate(process_reply(dict(round=1,memory_hash='a'*64))['explanation'])
    for _ in range(2):
        row=e.process(choice)
        assert row['status']=='numerical_unresolved' and row['q'] is None and row['reward'] is None
        assert row['physical_exclusion'] is False
    assert len(calls)==1 and ledger._counts['physics']==1
