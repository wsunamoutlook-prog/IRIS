"""Low-mass domain and mass-profile protocol; fixtures are not data validation."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

from dm_discovery.unified_evaluator import audits
from dm_discovery.unified_schema import UnifiedCandidate,UnifiedConfig
from dm_discovery.unified_ledger import WorkLedger

spec=importlib.util.spec_from_file_location('mass_profile_driver',Path(__file__).resolve().parents[1]/'benchmarks/mass_profile_20261018.py')
scan=importlib.util.module_from_spec(spec);spec.loader.exec_module(scan)


@pytest.mark.parametrize('spin',scan.SPINS)
@pytest.mark.parametrize('branch',scan.BRANCHES)
def test_low_mass_cards_fixed_mass_and_branch(spin,branch):
    x=scan.initial(50.,branch);family,c=scan.make_card(spin,50.,branch,x)
    item=UnifiedCandidate(id='test',family=family,amplitude_json=c.model_dump_json(),rationale='test')
    assert item.card().mass_GeV==50.
    assert (c.delta_keV==0)==(branch=='elastic')
    assert c.population.incoming_mass_fraction==1.
    if branch!='elastic':assert np.sign(c.delta_keV)==(1 if branch=='endothermic' else -1)
    # The archived driver's fixed grid still starts at 50 GeV. Native cards
    # now support the wider domain; 49 GeV is no longer a schema failure.
    assert scan.make_card(spin,49.,branch,x)[1].mass_GeV == 49.
    changed=x.copy();changed[-1]=100.
    with pytest.raises(ValueError):scan.make_card(spin,50.,branch,changed)


@pytest.mark.parametrize('spin',scan.SPINS)
@pytest.mark.parametrize('branch',scan.BRANCHES)
def test_low_mass_matching_and_finite_partial_waves(spin,branch):
    family,c=scan.make_card(spin,50.,branch,scan.initial(50.,branch))
    matching,wave=audits(family,c)
    assert matching is not None
    assert np.isfinite(wave['largest']) and wave['largest']<.5


def test_kinematic_bound_and_shared_starts():
    limits=[scan.delta_limit(m) for m in scan.MASSES]
    assert all(a<=b for a,b in zip(limits,limits[1:]))
    assert limits[0]<150 and limits[-1]<=400
    for branch in scan.BRANCHES:
        p=scan.make_population(100.,branch,8,3)
        assert np.array_equal(p,scan.make_population(100.,branch,8,3))
        assert p.shape==(8,len(scan.bounds(100.,branch)))


def test_raw_q_objective_failures_and_resume(tmp_path,monkeypatch):
    class Fixture:
        last_nuisance=None
        calls=0
        def evaluate(self,item,card):
            self.calls+=1
            if self.calls==2:return dict(status='unresolved',q=None,reason='fixture failure')
            return dict(status='scored',q=float(self.calls),reward=-100.,fit={'parameters':{}},card=card.model_dump(mode='json'))
    objective_values=[]
    def fake_de(fun,bounds,**kw):
        for x in kw['init'][:3]:objective_values.append(fun(x))
        return SimpleNamespace(success=False,message='finite fixture')
    monkeypatch.setattr(scan,'differential_evolution',fake_de)
    ledger=WorkLedger(tmp_path,UnifiedConfig(analysis_id='fixture'));fixture=Fixture()
    r=scan.de_stage('s0',100.,'endothermic','coarse',fixture,ledger,tmp_path)
    assert objective_values==[-1.,1e100,-3.]
    assert r['best']['q']==3. and len(r['failures'])==1
    old=ledger.counters()
    again=scan.de_stage('s0',100.,'endothermic','coarse',fixture,ledger,tmp_path)
    assert again==r and ledger.counters()==old and fixture.calls==3
