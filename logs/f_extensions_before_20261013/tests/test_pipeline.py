import copy
import json
from pathlib import Path
import numpy as np
import pytest
from scipy.integrate import quad
from dm_discovery.schemas import ModelSpec,Term,ScanConfig,digest
from dm_discovery.physics import (MN_GEV,PhysicsError,KEV_GEV,GEV2_CM2,C_CMS,DAY_SECONDS,
    speed_pdf,vmin,C_KMS)
from dm_discovery.matching import compile_model,exact_bilinear_amplitude
from dm_discovery.nuclear_backend import prepare_archive,target_properties,amplitude_squared
from dm_discovery.detector import synthetic_dataset,convolve
from dm_discovery.pipeline import evaluate_fixed,verify_stages
from dm_discovery.grammar import proposals


def nr_matrix(terms,q):
    sig=[np.array([[0,1],[1,0]],complex),np.array([[0,-1j],[1j,0]]),np.diag([1,-1])]
    sc=[np.kron(s/2,np.eye(2)) for s in sig];sn=[np.kron(np.eye(2),s/2) for s in sig]
    cq=sum(q[i]*sc[i] for i in range(3));nq=sum(q[i]*sn[i] for i in range(3))
    ops={'O1':np.eye(4),'O4':sum(sc[i]@sn[i] for i in range(3)),
         'O6':cq@nq/MN_GEV**2,'O10':1j*nq/MN_GEV,'O11':1j*cq/MN_GEV}
    return sum(t.proton*ops[t.operator] for t in terms)


@pytest.mark.parametrize('op',['SS','VV','AA','SP','PS','PP'])
@pytest.mark.parametrize('mass',[10.,50.,300.])
def test_matching_complex_amplitudes_not_just_squared(op,mass):
    m=ModelSpec(model_level='relativistic_EFT',terms=(Term(operator=op,proton=1.,neutron=1.),),
                mass_GeV=mass,applicability='archived_one_body_elastic_low_energy')
    nr,_=compile_model(m)
    angle=.83;p=1e-4
    q=p*np.array([-np.sin(angle),0,1-np.cos(angle)])
    expected=nr_matrix(nr.terms,q)
    actual=exact_bilinear_amplitude(op,mass,MN_GEV,p,angle)/(4*mass*MN_GEV)
    assert np.linalg.norm(actual-expected)/np.linalg.norm(expected)<1e-6


def test_AA_PP_relative_sign_interference():
    m=ModelSpec(model_level='relativistic_EFT',terms=(Term(operator='AA',proton=.2,neutron=.4),
        Term(operator='PP',proton=1e7,neutron=2e7)),applicability='archived_one_body_elastic_low_energy')
    nr,_=compile_model(m);p=1e-4;a=1.1
    actual=(.2*exact_bilinear_amplitude('AA',50,MN_GEV,p,a)+1e7*exact_bilinear_amplitude('PP',50,MN_GEV,p,a))/(4*50*MN_GEV)
    expected=nr_matrix(nr.terms,p*np.array([-np.sin(a),0,1-np.cos(a)]))
    assert np.linalg.norm(actual-expected)/np.linalg.norm(expected)<1e-6


@pytest.fixture(scope='module',params=['Xe129','Xe131'])
def archive(request):
    return prepare_archive(Path(__file__).resolve().parents[1],np.linspace(.05,38,512),request.param)


def test_real_archive_adapter_and_velocity_integral(archive):
    assert archive.payload['validation']['max_relative_error']<1e-10
    # Numerical integration uses the speed PDF, independently of analytic eta.
    m=ModelSpec(terms=(Term(operator='O4',proton=-2e-8,neutron=1e-7),
                      Term(operator='O6',proton=3e-6,neutron=-2e-5)),
                applicability='archived_one_body_elastic_low_energy')
    rates=archive.rate(archive.energy,m)
    mass,kg=target_properties(archive.target)
    for i in (0,127,400,511):
        a=float(amplitude_squared(archive.W[i],archive.q[i],archive.spin,m.terms))
        lo=float(vmin(archive.energy[i],m.mass_GeV,mass));hi=(m.halo.vesc_kms+m.halo.vlab_kms)/C_KMS
        integ=quad(lambda v:float(speed_pdf(v,m.halo))/v,lo,hi,epsabs=1e-5,epsrel=1e-7,
                   points=[(m.halo.vesc_kms-m.halo.vlab_kms)/C_KMS] if lo<(m.halo.vesc_kms-m.halo.vlab_kms)/C_KMS<hi else None)[0]
        reference=m.halo.rho_GeV_cm3/m.mass_GeV/kg*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*mass/(2*np.pi)*a*integ
        assert rates[i]==pytest.approx(reference,rel=2e-7)
    assert np.all(rates>=0)


def test_interference_and_coupling_homogeneity(archive):
    one=ModelSpec(terms=(Term(operator='O4',proton=2e-8,neutron=1e-7),),applicability='archived_one_body_elastic_low_energy')
    six=ModelSpec(terms=(Term(operator='O6',proton=-3e-6,neutron=-2e-5),),applicability=one.applicability)
    combined=ModelSpec(terms=one.terms+six.terms,applicability=one.applicability)
    a=archive.rate(archive.energy,combined);b=archive.rate(archive.energy,one)+archive.rate(archive.energy,six)
    assert np.max(abs(a-b))>.01*np.max(b)
    twice=ModelSpec(terms=tuple(Term(operator=t.operator,proton=2*t.proton,neutron=2*t.neutron) for t in combined.terms),applicability=one.applicability)
    np.testing.assert_allclose(archive.rate(archive.energy,twice),4*a,rtol=1e-13)


def test_full_chain_is_repeatable_and_target_checked(archive):
    d=synthetic_dataset(59,10000,10,archive)
    m=next(m for m in proposals(1,'expanded_elastic') if m.terms[0].operator=='AA' and len(m.terms)==1)
    a=evaluate_fixed(m,d,archive);b=evaluate_fixed(m,d,archive)
    assert a==b
    assert verify_stages(a['stages'],m.model_hash)==a['result_hash']
    tampered=copy.deepcopy(a['stages']);tampered[2]['payload']['rate_events_kg_day_keV_nr'][0]+=1
    with pytest.raises(ValueError,match='hash'):verify_stages(tampered,m.model_hash)
    bad=dict(d);bad['target']='natural_xenon';bad.pop('dataset_hash');bad['dataset_hash']=digest(bad)
    with pytest.raises(ValueError,match='target'):evaluate_fixed(m,bad,archive)
    bad=dict(d);bad['counts'][0]+=1
    with pytest.raises(ValueError,match='hash'):evaluate_fixed(m,bad,archive)


def test_archive_domain_and_no_silent_fallback(archive):
    m=ModelSpec(terms=(Term(operator='O1',proton=1e-9,neutron=1e-9),))
    with pytest.raises(PhysicsError):archive.rate(archive.energy,m)
    m=ModelSpec.model_validate({**m.model_dump(),'applicability':'archived_one_body_elastic_low_energy','splitting_keV':20})
    with pytest.raises(PhysicsError):archive.rate(archive.energy,m)
    with pytest.raises(PhysicsError):prepare_archive(Path.cwd(),[1,248],'Xe129')
    with pytest.raises(PhysicsError):target_properties('natural_xenon')
    with pytest.raises(ValueError):ScanConfig(nuclear_backend='wimpydd_archive')


def test_scalar_vector_cancellation_is_not_false_zero():
    m=ModelSpec(model_level='relativistic_EFT',terms=(Term(operator='SS',proton=1,neutron=1),Term(operator='VV',proton=-1,neutron=-1)))
    with pytest.raises(PhysicsError,match='subleading'):compile_model(m)


def test_dataset_auxiliary_is_used():
    d=synthetic_dataset(2,10000)
    m=ModelSpec(terms=(Term(operator='O1',proton=0,neutron=0),))
    old=evaluate_fixed(m,d)
    d['background_aux_observation']=1.9;d.pop('dataset_hash');d['dataset_hash']=digest(d)
    new=evaluate_fixed(m,d)
    assert new['background_scale']>old['background_scale']
    assert new['delta_logL_vs_background']==0


@pytest.mark.parametrize('target',['Xe129','Xe131'])
def test_archive_O1_zero_momentum_coherent_charge(target):
    # Predeclared 0.5% tolerance for rounded published nuclear polynomial tables.
    r=prepare_archive(Path(__file__).resolve().parents[1],[1e-6,1e-5],target)
    A=int(target[2:])
    for cp,cn in [(1,0),(0,1),(1,1),(.3,-.1)]:
        actual=amplitude_squared(r.W[0],r.q[0],r.spin,[Term(operator='O1',proton=cp,neutron=cn)])
        assert actual==pytest.approx((54*cp+(A-54)*cn)**2,rel=.005)


def test_cache_tampering_fails_closed(tmp_path):
    root=Path(__file__).resolve().parents[1]
    prepare_archive(root,[1.,2.],'Xe129',tmp_path)
    p=next(tmp_path.glob('*/response.json'));d=json.loads(p.read_text());d['payload']['W'][0][0][0][0]+=1
    p.write_text(json.dumps(d))
    with pytest.raises(PhysicsError,match='integrity'):prepare_archive(root,[1.,2.],'Xe129',tmp_path)


def test_release_inspector_rejects_html_traversal_and_inventories(tmp_path):
    import zipfile
    from dm_discovery.release_inspection import inspect_release
    p=tmp_path/'challenge.zip';p.write_text('<!DOCTYPE html><html>captcha</html>')
    with pytest.raises(ValueError,match='HTML'):inspect_release(p)
    p=tmp_path/'bad.zip'
    with zipfile.ZipFile(p,'w') as z:z.writestr('../wrong.yaml','x: 1')
    with pytest.raises(ValueError,match='Unsafe'):inspect_release(p)
    p=tmp_path/'good.zip'
    with zipfile.ZipFile(p,'w') as z:
        z.writestr('submission.yaml','name: Example\ndata_file: table.yaml\n')
        z.writestr('table.yaml','independent_variables: []\ndependent_variables: []\n')
    r=inspect_release(p)
    assert len(r['files'])==2 and r['submission_tables'][0]['data_file']=='table.yaml'
    assert r['status']=='inventoried_not_validated' and r['inference_tier'] is None


def test_profile_likelihood_includes_physical_boundary():
    from dm_discovery.likelihoods import profiled_nll
    nll,scale=profiled_nll(np.zeros(3),np.zeros(3),np.ones(3),aux=-2)
    assert scale==0 and nll==pytest.approx(50)


def test_independent_pn_fit_records_exact_parameter_model(tmp_path):
    from dm_discovery.search import optimize,parameter_model
    data=synthetic_dataset(4,10000,10)
    m=ModelSpec(terms=(Term(operator='O1',proton=1e-9,neutron=1e-9),))
    cfg=ScanConfig(evaluations_per_model=30,max_physics_calls=30,fit_parameterization='independent_pn')
    result=optimize(m,data,cfg,tmp_path,'fixture',1)
    assert result['parameter_count']==4 and result['physics_calls']<=30
    assert result['nll_best']<=result['nll_background']+1e-10
    final=json.loads((tmp_path/result['evaluator_artifact']['path']).read_text())
    assert final['nll']==result['nll_best']
    assert final['model_hash']==ModelSpec.model_validate(result['best_model']).model_hash
    flipped=parameter_model(m,[50,2,-3],'independent_pn')
    assert flipped.terms[0].proton==pytest.approx(2e-9)
    assert flipped.terms[0].neutron==pytest.approx(-3e-9)


def test_whole_search_calibration_is_seeded_and_counts_all_models(tmp_path):
    from dm_discovery.calibration import search_statistic,bootstrap_dataset
    cfg=ScanConfig(seed=13,max_proposals=9,evaluations_per_model=12,max_physics_calls=108,toys=0)
    data=synthetic_dataset(13,10000)
    a=bootstrap_dataset(data,np.random.default_rng(900),0)
    b=bootstrap_dataset(data,np.random.default_rng(900),0)
    assert a==b and a['background_aux_observation']!=1
    x=search_statistic(cfg,a,tmp_path/'a','fixture')
    y=search_statistic(cfg,b,tmp_path/'b','fixture')
    assert x==y and x['models']==6 and len(x['statuses'])==9 and x['physics_calls']<=108


def test_shared_cache_lock_waits_for_builder(tmp_path):
    import threading
    from dm_discovery.nuclear_backend import nuclear_cache_lock
    entered=threading.Event();waiting=threading.Event()
    def reader():
        waiting.set()
        with nuclear_cache_lock(tmp_path):entered.set()
    with nuclear_cache_lock(tmp_path):
        thread=threading.Thread(target=reader);thread.start()
        assert waiting.wait(1) and not entered.is_set()
    thread.join(timeout=2)
    assert entered.is_set() and not thread.is_alive()


def test_invalid_parameter_response_is_recorded_not_zero_signal(tmp_path,monkeypatch):
    from dm_discovery import search
    original=search.evaluate_fixed
    def reject_positive(model,*args,**kwargs):
        if model.terms[0].proton!=0:
            raise PhysicsError('unreliable_nuclear_response','test failure of response at nonzero coupling')
        return original(model,*args,**kwargs)
    monkeypatch.setattr(search,'evaluate_fixed',reject_positive)
    m=ModelSpec(terms=(Term(operator='O1',proton=1e-9,neutron=1e-9),))
    result=search.optimize(m,synthetic_dataset(3,10000),ScanConfig(evaluations_per_model=12,max_physics_calls=12),tmp_path,'fixture',1)
    assert result['invalid_parameter_points']>0
    assert result['parameter_domain_coverage']=='restricted_by_invalid_points'
    assert result['best_parameters']['strength']==0
    assert result['nll_best']==result['nll_background']
    invalid=[x for x in result['parameter_samples'] if x['status']=='unreliable_nuclear_response']
    assert all(x['nll'] is None and 'coordinates' in x for x in invalid)
    assert result['parameter_samples'][-1]['final_recheck']


def test_negative_archived_response_fails_instead_of_clipping(archive):
    from dm_discovery.nuclear_backend import ArchivedResponse
    payload=copy.deepcopy(archive.payload)
    payload['W'][0][0]=[[-1.,0.],[0.,-1.]]
    corrupted=ArchivedResponse(payload)
    model=ModelSpec(terms=(Term(operator='O1',proton=1e-9,neutron=1e-9),),applicability='archived_one_body_elastic_low_energy')
    with pytest.raises(PhysicsError,match='Negative') as exc:corrupted.rate(corrupted.energy,model)
    assert exc.value.status=='unreliable_nuclear_response'


def test_archived_rate_overflow_is_explicit_physics_failure(archive):
    from dm_discovery.schemas import Halo
    model=ModelSpec(terms=(Term(operator='O1',proton=1.,neutron=1.),),
        applicability='archived_one_body_elastic_low_energy',halo=Halo(rho_GeV_cm3=1e308))
    with pytest.raises(PhysicsError,match='recoil rate') as exc:
        archive.rate(archive.energy,model)
    assert exc.value.status=='numerical_failure'
