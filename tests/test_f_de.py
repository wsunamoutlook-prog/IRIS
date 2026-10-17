from pathlib import Path
import json
import numpy as np
import pytest
from dm_discovery.f_de import Atom, Family, Round, CachedSignal, run_round
from dm_discovery.f_grammar import FBlock, FCandidate, Expression
from dm_discovery.f_lz_latest import LatestFEvaluator, signal_bank
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('delta',[350.,-350.])
def test_known_direct_F_support_survives_ill_conditioned_transition_chart(delta):
    from dm_discovery.f_grammar import candidate_audit
    c=FCandidate(name='heavy_direct',mass_GeV=4000,delta_keV=delta,
                 blocks=(FBlock(direction=7),FBlock(direction=13)))
    r=candidate_audit(c)
    assert r['active_chart_directions']==[7,13]
    assert all(p['chart_status']=='direct_chart' and p['reconstruction_error']<1e-12 for p in r['spin_checks'])


def family(**kwargs):
    defaults = dict(name='mixed', atoms=(Atom(block=FBlock(direction=1)),
                    Atom(block=FBlock(direction=4), scale=1000, power=1)),
                    bounds=((2.7, 3.5), (-100, 380), (-1.2, 2), (-2, 2), (-1, 1)),
                    initial=(3., 350., 1., .4, .2), seed=123, population=8, generations=1)
    return Family(**dict(defaults, **kwargs))


def test_multiple_F_continuous_parameters_and_mass_dimension():
    f = family(); x = np.array(f.initial); c = f.card(x)
    from dm_discovery.amplitude_space import ElasticPoint
    p = ElasticPoint(m_chi=c.mass_GeV, m_target=.93891875434, momentum=.15, cos_theta=.2)
    v = -p.t/c.reference_GeV**2
    actual = c.f_vector(p)['F']
    assert actual[1] == pytest.approx(1e-8*(1+.2*v))
    assert actual[4] == pytest.approx(1e-8*1000*.4*v)
    assert np.count_nonzero(actual) == 2
    x[2] = -.7; x[3] = -.3
    changed = f.card(x)
    np.testing.assert_allclose(changed.f_vector(p, 'neutron')['F'], -.7*changed.f_vector(p)['F'])
    assert changed.f_vector(p)['F'][4] < 0
    with pytest.raises(ValueError): f.card([6, *x[1:]])
    with pytest.raises(ValueError): family(initial=(3,350,1,.4))


@pytest.mark.parametrize('mass,delta,ratio,mix,slope', [(1000,350,1,.4,.2),(800,330,-.7,-.3,-.5)])
def test_cached_forward_is_original_not_a_surrogate(mass,delta,ratio,mix,slope):
    e = LatestFEvaluator(ROOT, ROOT/'benchmarks/f_signal_kernels_20261013', ROOT/'benchmarks/f_spin_bank_20261013')
    cached = CachedSignal(e)
    c = family().card([np.log10(mass),delta,ratio,mix,slope])
    s, a = cached(c); direct, b, _ = signal_bank(ROOT,e.kernels,c,e.spinbank)
    assert a['reference_selected_count'] == pytest.approx(b['reference_selected_count'],rel=1e-12)
    for g in ([0,0],[.37,-.48],[1.1,.8]):
        v,d = s.evaluate(g); w,dw = direct.evaluate(g)
        np.testing.assert_allclose(v,w,rtol=2e-11,atol=1e-15)
        np.testing.assert_allclose(d,dw,rtol=2e-9,atol=1e-14)


def test_round_budget_fixed_penalty_and_empty_memory():
    f=family(); base=dict(number=1,parent_memory_hash=digest(dict(rounds=[],families=[])),strategy='test',families=(f,))
    assert Round(**base).penalty == .15
    with pytest.raises(ValueError): Round(**dict(base,penalty=.1))
    with pytest.raises(ValueError): Round(**dict(base,families=(f,f)))


def test_de_feedback_final_gate_and_no_budget_reset(tmp_path, monkeypatch):
    import dm_discovery.f_de as module
    root=tmp_path/'root';root.mkdir();(root/'logs').mkdir()
    (root/'logs/validation_summary.json').write_text(json.dumps(dict(status='passed',source_hash=source_fingerprint(root))))
    class Engine:
        def __init__(self,c=None):self.c=c
        def profile(self,*a,**kw):
            value=10. if self.c is None else 6.+(self.c.mass_GeV-1200.)**2/1e6
            return dict(converged=True,kkt=0.,message='test',optimizer_evaluations=1,
                        evaluation=dict(nll=value,parameters={'signal_strength':1.}))
    class Evaluator:
        contract={'dataset_hash':'synthetic','inference_tier':'synthetic_test'}
        def __init__(self,*a):self.spinbank=None
        def validated_null(self,profile,out):self.null=profile(Engine(),None,None)
        def make(self,s=None):return Engine(s)
        def evaluate(self,c,out,penalty):
            return dict(status='unresolved_final',reward=None,reason='Synthetic final gate deliberately fails')
    monkeypatch.setattr(module,'LatestFEvaluator',Evaluator)
    monkeypatch.setattr(module,'CachedSignal',lambda e:lambda c:(c,{'reference_selected_count':1.}))
    monkeypatch.setattr(module,'compile_nr',lambda c:(None,None))
    monkeypatch.setattr(module,'matching_audit',lambda c,f:{'maximum_relative_error':0.})
    out=tmp_path/'run';p=Round(number=1,parent_memory_hash=digest(dict(rounds=[],families=[])),strategy='synthetic test',families=(family(),))
    r=run_round(root,out,p)[0]
    assert r['DE_calls']==16 and r['screened']==16 and r['best'] is None
    trials=[json.loads(line) for line in (out/'round_01/mixed/trials.jsonl').read_text().splitlines()]
    assert len({row['parameters']['log10_mass_GeV'] for row in trials})>8
    assert all(row['final_reward'] is None for row in trials)
    with pytest.raises(ValueError,match='reserved'): run_round(root,out,p)
    mem=json.loads((out/'memory.json').read_text())
    bad=p.model_copy(update={'number':2,'parent_memory_hash':'wrong'})
    with pytest.raises(ValueError,match='stale'): run_round(root,out,bad)
    assert len(mem['rounds'])==1
