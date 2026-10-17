import copy
import numpy as np
import pytest
from dm_discovery.schemas import ModelSpec,Term,digest
from dm_discovery.detector import synthetic_dataset
from dm_discovery.pipeline import evaluate_fixed,verify_stages,verify_evaluation,validate_dataset
from dm_discovery.physics import PhysicsError
from dm_discovery.likelihoods import extended_nll,extended_pdf_nll


def hashed(d):
    d=copy.deepcopy(d);d.pop('dataset_hash',None);d['dataset_hash']=digest(d);return d


@pytest.mark.parametrize('field,value',[
    ('nuclear_backend','wimpydd_archive'),('target','Xe129'),('nuclear_response_hash','a'*64),
    ('source','LZ official data'),('surprise',12),('injection_signal',[1]*14),
    ('counts',[True]*14),('counts',[2**53]*14),('background',[1]*13),('seed',-1),('exposure_kg_day','1000'),
])
def test_rehashed_but_inconsistent_datasets_rejected(field,value):
    d=synthetic_dataset(5,1000);d[field]=value
    with pytest.raises(ValueError):validate_dataset(hashed(d))


def test_dataset_missing_required_field_and_zero_likelihood_are_explicit():
    d=synthetic_dataset(5,1000);d.pop('background_aux_sigma')
    with pytest.raises(ValueError):validate_dataset(hashed(d))
    d=synthetic_dataset(5,1000);d['background']=[0.]*14;d['counts']=[1]*14
    m=ModelSpec(terms=(Term(operator='O1',proton=0,neutron=0),))
    with pytest.raises(PhysicsError) as exc:evaluate_fixed(m,hashed(d))
    assert exc.value.status=='zero_likelihood'


def test_complete_stage_chain_and_summary_consistency():
    d=synthetic_dataset(5,1000)
    m=ModelSpec(terms=(Term(operator='O1',proton=1e-9,neutron=1e-9),))
    r=evaluate_fixed(m,d)
    assert verify_evaluation(r,d)==r['result_hash']
    for fragment in ([],r['stages'][:-1],r['stages'][1:]):
        with pytest.raises(ValueError):verify_stages(fragment,m.model_hash)
    for field,value in [('analysis_id','wrong'),('nll',-999),('signal_total',999),('backend_hash','f'*64),('background_null_scale',99),('global_pvalue',1e-8)]:
        altered=copy.deepcopy(r);altered[field]=value
        with pytest.raises(ValueError):verify_evaluation(altered)
    other=synthetic_dataset(6,1000)
    with pytest.raises(ValueError):verify_evaluation(r,other)


def test_extended_pdf_known_normalized_mixture_and_legacy_equivalence():
    # On x in [0,2], f_s=x/2 and f_b=1/2 both integrate to 1.
    x=np.array([.1,.8,1.8]);s=x/2;b=np.full(3,.5)
    expect=5-np.log(2*s+3*b).sum()+.4
    assert extended_pdf_nll(2,3,s,b,.4)==pytest.approx(expect)
    assert extended_nll(2,3,2*s,3*b,.4)==pytest.approx(expect)
    assert extended_pdf_nll(0,3,[],[])==3
    assert extended_pdf_nll(0,0,[],[])==0
    assert np.isinf(extended_pdf_nll(0,0,[.5],[.5]))


@pytest.mark.parametrize('kind',['nan_yield','infinite_pdf','negative_pdf','matrix_pdf','zero_yield_intensity'])
def test_extended_likelihood_invalid_inputs(kind):
    with pytest.raises(ValueError):
        if kind=='nan_yield':extended_pdf_nll(np.nan,1,[1],[1])
        elif kind=='infinite_pdf':extended_pdf_nll(1,1,[np.inf],[1])
        elif kind=='negative_pdf':extended_pdf_nll(1,1,[-1],[1])
        elif kind=='matrix_pdf':extended_pdf_nll(1,1,[[1]],[[1]])
        else:extended_nll(0,1,[1],[1])


def test_tiny_mixture_uses_logarithms_without_false_zero():
    nll=extended_pdf_nll(1e-200,1e-200,[1e-200],[2e-200])
    assert np.isfinite(nll)
    assert nll==pytest.approx(-np.log(3)-400*np.log(10**-1))


def test_unvalidated_model_copy_cannot_bypass_pipeline_schema():
    m=ModelSpec(terms=(Term(operator='O1',proton=1e-9,neutron=1e-9),))
    with pytest.raises(ValueError):evaluate_fixed(m.model_copy(update={'dm_spin':1.}),synthetic_dataset(5,1000))


def test_report_data_mismatch_refuses_before_opening_store(tmp_path,monkeypatch):
    import json
    from dm_discovery import search,EVALUATOR_VERSION
    from dm_discovery.likelihoods import LIKELIHOOD_VERSION
    directory=tmp_path/'runs/synthetic_test/example';directory.mkdir(parents=True)
    data=synthetic_dataset(3,1000)
    (directory/'dataset.json').write_text(json.dumps(data))
    (directory/'run_manifest.json').write_text(json.dumps(dict(source_hash=search.source_fingerprint(tmp_path),
        evaluator_version=EVALUATOR_VERSION,likelihood_version=LIKELIHOOD_VERSION,dataset_hash='0'*64)))
    (directory/'model_ranking.csv').write_text('existing ranking\n')
    def forbidden(*args):raise AssertionError('Store must not open before dataset verification')
    monkeypatch.setattr(search,'Store',forbidden)
    with pytest.raises(ValueError,match='dataset'):search.report(directory)
    assert (directory/'model_ranking.csv').read_text()=='existing ranking\n'


def test_joint_runner_records_profiles_with_hard_budget(tmp_path):
    from pathlib import Path
    import json,yaml
    from dm_discovery.joint_runner import run_joint,JointRunConfig
    from dm_discovery.search import source_fingerprint
    config=JointRunConfig.model_validate(yaml.safe_load((Path(__file__).resolve().parents[1]/'configs/joint_synthetic.yaml').read_text()))
    (tmp_path/'logs').mkdir()
    (tmp_path/'logs/validation_summary.json').write_text(json.dumps({'status':'passed','source_hash':source_fingerprint(tmp_path)}))
    result=run_joint(tmp_path,config)
    assert result['status']=='completed' and result['profiles']==5 and result['converged_profiles']==5
    assert result['optimizer_evaluations']<=5*config.max_evaluations
    assert result['result_evaluations']==5 and result['physics_calls']==0
    saved=json.loads((Path(result['output_dir'])/'profile_000.json').read_text())
    assert saved['analysis_id']==config.spec.analysis_id
    assert saved['evaluation']['analysis_id']==config.spec.analysis_id
