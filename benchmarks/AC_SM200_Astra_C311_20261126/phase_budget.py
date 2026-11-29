"""Validated cumulative limits for this one Astra continuation."""
from contextlib import contextmanager
from unittest.mock import patch

from pydantic import Field, model_validator

from dm_discovery import joint_search as js, parallel_de
from dm_discovery.joint_policy import JointConfig
from dm_discovery.unified_schema import UnifiedConfig


START = 262
END = 311
PARENT_POINTS = 221003
NEW_POINTS = (END - START + 1) * 1000
LIMIT = PARENT_POINTS + NEW_POINTS


class PhaseConfig(JointConfig):
    point_budget: int = Field(ge=LIMIT, le=LIMIT)

    @model_validator(mode='after')
    def check_phase(self):
        if ((self.arm, self.rounds, self.api_budget, self.structure_policy, self.workers)
                != ('C', END, END, 'agent_structure_c_v1', 8)
                or not self.sm_competition or (self.agent_points, self.points_per_round) != (750, 1000)):
            raise ValueError('Unexpected Astra C262-C311 configuration')
        return self


class PhaseRuntime(UnifiedConfig):
    max_de_calls: int = Field(ge=LIMIT, le=LIMIT)
    max_physics_calls: int = Field(ge=LIMIT, le=LIMIT)

    @model_validator(mode='after')
    def check_phase(self):
        if (self.analysis_id, self.max_rounds, self.de_workers) != ('joint_C', END, 8):
            raise ValueError('Unexpected C311 worker configuration')
        return self


def from_parent(old):
    cfg = JointConfig.model_validate(old)
    if ((cfg.rounds, cfg.api_budget, cfg.point_budget) != (261, 261, 230000)
            or (cfg.agent_points, cfg.points_per_round, cfg.workers) != (750, 1000, 8)):
        raise ValueError('Unexpected C261 parent configuration')
    return PhaseConfig.model_validate(dict(old, rounds=END, api_budget=END, point_budget=LIMIT))


_original_runtime = js.runtime_config
_original_worker_init = parallel_de.worker_init


def runtime_config(cfg, live=False):
    if type(cfg) is not PhaseConfig:
        return _original_runtime(cfg, live)
    with patch.object(js, 'UnifiedConfig', PhaseRuntime):
        return _original_runtime(cfg, live)


def phase_worker_init(*args):
    # Spawned workers revalidate the serialized contract in their own process.
    with patch.object(parallel_de, 'UnifiedConfig', PhaseRuntime):
        return _original_worker_init(*args)


@contextmanager
def budget_scope():
    with patch.object(js, 'runtime_config', runtime_config), patch.object(parallel_de, 'worker_init', phase_worker_init):
        yield
