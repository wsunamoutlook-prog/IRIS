"""Budget arithmetic and a real DE loop on a mathematical fixture; no API."""
import math
from pathlib import Path

import pytest

from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unified_agent import optimize
from dm_discovery.unified_ledger import WorkLedger
from test_mass_domain_log import candidate

ROOT=Path(__file__).resolve().parents[1]


def config():
    return UnifiedConfig.model_validate_json((ROOT/'configs/unified_live500_de500_sol61_20261019.json').read_text())


def test_new_budget_and_historical_contract_are_distinct():
    new=config()
    old=UnifiedConfig.model_validate_json((ROOT/'configs/unified_live500_sol61_20261018.json').read_text())
    assert new.analysis_id!=old.analysis_id
    assert new.de_population*(new.de_generations+1)==500
    assert old.de_population*(old.de_generations+1)==40
    assert new.max_rounds==new.provider.max_api_calls==500
    assert new.candidates_per_round==1
    assert new.max_de_calls==new.max_physics_calls==250000==new.max_rounds*500
    assert new.max_profile_calls==3*(new.max_physics_calls+1)
    assert new.max_total_reserved_evaluations==new.max_profile_calls*new.max_profile_evaluations
    expected_changes={'analysis_id','de_population','de_generations','max_de_calls','max_physics_calls','max_profile_calls','max_total_reserved_evaluations'}
    assert {k for k,v in new.model_dump().items() if v!=old.model_dump()[k]}==expected_changes
    for name in ('max_de_calls','max_physics_calls','max_profile_calls','max_total_reserved_evaluations'):
        invalid=new.model_dump();invalid[name]+=1
        with pytest.raises(ValueError):UnifiedConfig.model_validate(invalid)


def test_exactly_500_de_evaluations_and_durable_replay(tmp_path):
    cfg=config();item=candidate(mass=1800.)
    class MathematicalFixture:
        calls=0
        def evaluate(self,item,card):
            self.calls+=1
            q=-(math.log10(card.mass_GeV)-2.123456789)**2
            return dict(status='scored',q=q,reward=q,card=card.model_dump(mode='json'))
    fixture=MathematicalFixture();ledger=WorkLedger(tmp_path,cfg)
    result=optimize(item,cfg,ledger,fixture,1)
    assert fixture.calls==result['evaluations']==500
    assert ledger.counters()['reserved']['de']==500
    feedback=result['optimization_feedback']
    assert feedback['population_size']==25 and feedback['generation_budget']==19
    assert len(feedback['progress'])==20
    assert all(g['evaluations']==25 for g in feedback['progress'])
    assert result['global_optimum_certified'] is False
    # Reuse exactly saved work, without evaluating a second time or doubling budget.
    replay=optimize(item,cfg,WorkLedger(tmp_path,cfg),fixture,1)
    assert replay==result and fixture.calls==500
