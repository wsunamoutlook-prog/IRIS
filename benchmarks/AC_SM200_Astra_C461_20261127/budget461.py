"""Cumulative coordinator and worker budgets bound to the completed C311 ledger."""
from contextlib import contextmanager
from unittest.mock import patch
from pydantic import Field, model_validator

import phase_budget as parent
from dm_discovery import joint_search as js, parallel_de
from dm_discovery.joint_policy import JointConfig
from dm_discovery.unified_schema import UnifiedConfig


FIRST, LAST = 312, 461
BASE_POINTS = parent.PARENT_POINTS
ADDITIONAL = (LAST-FIRST+1) * 1000
CAP = BASE_POINTS + 200 * 1000
MIN_CAP = BASE_POINTS + ADDITIONAL


def point_limit(closed_points):
    if type(closed_points) is not int or not BASE_POINTS <= closed_points <= parent.LIMIT:
        raise ValueError('C311 point total falls outside its authorized range')
    return closed_points + ADDITIONAL


class Search(JointConfig):
    point_budget: int = Field(ge=MIN_CAP, le=CAP)

    @model_validator(mode='after')
    def stage(self):
        if ((self.arm, self.rounds, self.api_budget, self.structure_policy, self.workers)
                != ('C', LAST, LAST, 'agent_structure_c_v1', 8) or not self.sm_competition
                or (self.agent_points,self.points_per_round) != (750,1000)):
            raise ValueError('Unexpected Astra C312-C461 search configuration')
        return self


class Runtime(UnifiedConfig):
    max_de_calls: int = Field(ge=MIN_CAP, le=CAP)
    max_physics_calls: int = Field(ge=MIN_CAP, le=CAP)

    @model_validator(mode='after')
    def stage(self):
        if (self.max_de_calls != self.max_physics_calls or
                (self.analysis_id,self.max_rounds,self.de_workers) != ('joint_C',LAST,8)):
            raise ValueError('Unexpected C461 serialized worker limits')
        return self


def from_terminal(parent_config, closed_points):
    old = parent.PhaseConfig.model_validate(parent_config)
    return Search.model_validate(dict(old.model_dump(mode='json'), rounds=LAST, api_budget=LAST,
                                      point_budget=point_limit(closed_points)))


def runtime(cfg, live=False):
    if type(cfg) is not Search:
        return parent.runtime_config(cfg,live)
    with patch.object(js,'UnifiedConfig',Runtime):
        return parent._original_runtime(cfg,live)


def worker_init(*args):
    with patch.object(parallel_de,'UnifiedConfig',Runtime):
        return parent._original_worker_init(*args)


@contextmanager
def scope():
    with patch.object(js,'runtime_config',runtime), patch.object(parallel_de,'worker_init',worker_init):
        yield
