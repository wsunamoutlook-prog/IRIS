"""Independent exact-kinematics checks; no provider or experimental fit."""
import json
from pathlib import Path
from types import SimpleNamespace

import mpmath as mp
import numpy as np
import pytest
from scipy.optimize import brentq

from dm_discovery import f_transitions as ft
from dm_discovery.physics import MN_GEV

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT/'tests/fixtures/transition_bracket_cards_20261030.json'


def direct_energy_root(m, q, v, delta):
    # Independent high-precision, un-rationalized energy equation and
    # bisection on an unrelated broad interval; no production root/estimate.
    with mp.workdps(70):
        m, q, v, delta, n = map(lambda z: mp.mpf(str(z)), (m, q, v, delta, MN_GEV))
        x = m*n/(m+n)*v
        def difference(z):
            return (mp.sqrt(m*m+x*x+z*z)+mp.sqrt(n*n+x*x+z*z)
                    -mp.sqrt((m+delta)**2+x*x+(z-q)**2)
                    -mp.sqrt(n*n+x*x+(z-q)**2))
        a, b = -mp.mpf('1000000'), mp.mpf('1000000')
        assert difference(a)<0<difference(b)
        for _ in range(240):
            c=(a+b)/2
            if difference(c)<0:a=c
            else:b=c
        return float((a+b)/2)


@pytest.mark.parametrize('m,delta',[(10.561338854808815,-.009116870735464563),
                                  (10.034547103487311,-.0080117880926013895)])
@pytest.mark.parametrize('v',[.0005,.002])
def test_repaired_root_matches_independent_energy_equation(m,delta,v):
    q=.005
    point=ft.transition_qv(m,q,v,delta);vectors=point.vectors()
    root=direct_energy_root(m,q,v,delta)
    assert vectors[0,3]==pytest.approx(root,rel=3e-14,abs=1e-14)
    np.testing.assert_allclose(vectors[0]+vectors[1],vectors[2]+vectors[3],rtol=1e-14,atol=1e-13)
    masses=np.array([m,MN_GEV,m+delta,MN_GEV])
    np.testing.assert_allclose(vectors[:,0]**2-np.sum(vectors[:,1:]**2,axis=1),masses**2,rtol=5e-14,atol=1e-13)
    assert abs(point.energy_residual)<1e-16
    # Time-reversed channel reflected into the same q-positive chart.
    mu=m*MN_GEV/(m+MN_GEV);mb=m+delta;mub=mb*MN_GEV/(mb+MN_GEV)
    reverse=ft.transition_qv(mb,q,mu/mub*v,-delta).vectors()
    assert reverse[0,3]==pytest.approx(q-vectors[0,3],rel=3e-14)


@pytest.mark.parametrize('m',[1.,1000.,100000.])
@pytest.mark.parametrize('delta',[-.2,-.0003,0.,.0003,.001])
def test_declared_mass_splitting_envelope_conserves_energy(m,delta):
    for q in (.005,.15,.45):
        point=ft.transition_qv(m,q,.002,delta)
        v=point.vectors()
        np.testing.assert_allclose(v[0]+v[1],v[2]+v[3],rtol=2e-14,atol=2e-10)
        assert abs(point.energy_residual)<1e-14


@pytest.mark.parametrize('delta',[-.0003,0.,.0003])
def test_original_bracket_solutions_are_unchanged(delta):
    m,q,v=1000.,.12,.002;n=MN_GEV;x=m*n/(m+n)*v
    def difference(z):
        ei,ef,ni,nf=(np.hypot(M,np.hypot(x,Z)) for M,Z in
                     ((m,z),(m+delta,z-q),(n,z),(n,z-q)))
        D=2*z*q-q*q
        return (D-delta*(2*m+delta))/(ei+ef)+D/(ni+nf)
    estimate=q/2+m*n/(m+n)*delta/q;span=abs(estimate)+q+abs(delta)+1
    old=brentq(difference,estimate-span,estimate+span,xtol=1e-15)
    assert ft.transition_qv(m,q,v,delta).vectors()[0,3]==old


@pytest.mark.parametrize('kind',['unbracketed','nonfinite','solver'])
def test_numerical_failure_is_typed_and_bounded(monkeypatch,kind):
    if kind=='unbracketed':
        with pytest.raises(ArithmeticError,match='unresolved after 2'):
            ft._transition_root(lambda z:1.,0.,1.,max_expansions=2)
    elif kind=='nonfinite':
        with pytest.raises(ArithmeticError,match='nonfinite'):
            ft._transition_root(lambda z:np.nan,0.,1.)
    else:
        def fail(*args,**kwargs):raise RuntimeError('artificial convergence failure')
        monkeypatch.setattr(ft,'brentq',fail)
        with pytest.raises(ArithmeticError,match='exact root solve failed'):
            ft._transition_root(lambda z:z,0.,1.)


def test_actual_cards_keep_the_original_matching_ceiling():
    from dm_discovery.f_grammar import FCandidate
    from dm_discovery.f_matching import compile_nr,matching_audit
    first,second=json.loads(CARDS.read_text())
    card=FCandidate.model_validate(first['card'])
    with pytest.raises(NotImplementedError,match='0.908181.*predeclared .10'):
        matching_audit(card,compile_nr(card)[0])
    card=FCandidate.model_validate(second['card'])
    report=matching_audit(card,compile_nr(card)[0])
    assert report['maximum_relative_error']==pytest.approx(.0833902472421622,rel=1e-10)


def test_failed_solver_is_unscored_and_old_cache_is_not_reused(tmp_path):
    from dm_discovery import EVALUATOR_VERSION
    from dm_discovery.f_grammar import FCandidate,FBlock
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    from dm_discovery.unified_ledger import WorkLedger
    from dm_discovery.unified_schema import UnifiedConfig
    cfg=UnifiedConfig(analysis_id='root_failure_fixture')
    evaluator=object.__new__(UnifiedEvaluator)
    evaluator.config=cfg;evaluator.contract={};evaluator.ledger=WorkLedger(tmp_path,cfg)
    card=FCandidate(name='fixture',blocks=(FBlock(direction=0),))
    item=SimpleNamespace(family='fermion',normalization='profiled_amplitude',coordinates=())
    def fail(*args):return ft._transition_root(lambda z:1.,0.,1.,max_expansions=1)
    evaluator._evaluate=fail
    result=evaluator.evaluate(item,card)
    assert result['status']=='numerical_unresolved'
    assert result['q'] is None and result['reward'] is None
    event=next(iter(evaluator.ledger.reserved.values()))
    identity=event['identity']
    assert identity['evaluator_version']==EVALUATOR_VERSION
    from dm_discovery.schemas import digest
    legacy={k:v for k,v in identity.items() if k!='evaluator_version'}
    assert digest(legacy)!=event['key']
