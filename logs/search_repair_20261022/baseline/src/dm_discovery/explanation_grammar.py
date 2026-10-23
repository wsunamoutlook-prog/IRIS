"""Data-only hypotheses: reasoning is wider than the registered evaluators."""
from typing import Literal
from pydantic import Field, model_validator
from .schemas import Strict, Halo, digest
from .f_grammar import FCandidate
from .agent_providers import ProviderConfig

VERSION = 'explanation-grammar-1.0.0'
Scenario = Literal['reference', 'split_selection', 'high_charge_0p8',
                   'high_charge_1p0', 'transfer_half', 'transfer_double',
                   'control_contamination']
SCENARIOS = {
    'reference': dict(extra=0, evidence='existing measured nuisances; conditional moment response'),
    'split_selection': dict(extra=1, split=True, evidence='unknown low/high EC selection; no invented prior'),
    'high_charge_0p8': dict(extra=0, high=.8, evidence='uncalibrated high-energy EC mean-charge diagnostic'),
    'high_charge_1p0': dict(extra=0, high=1., evidence='uncalibrated high-energy EC mean-charge diagnostic'),
    'transfer_half': dict(extra=0, transfer=.5, evidence='uncalibrated MSSI control-to-science transfer diagnostic'),
    'transfer_double': dict(extra=0, transfer=2., evidence='uncalibrated MSSI control-to-science transfer diagnostic'),
    'control_contamination': dict(extra=12, contamination=True, evidence='unknown contamination of disjoint controls ONLY'),
}
BLOCKERS = {
    'neutrino_scattering': ['declared on-shell external states and SM/new interference',
        'validated nuclear/atomic matching and full source spectrum', 'mapped independent neutrino constraints'],
    'source_driven_dark': ['production amplitude and constrained incident flux',
        'non-SHM recoil and detector calculation', 'source-specific cross-check data'],
    'neutron_transport': ['source spectrum/rate and evaluated nuclear scattering data',
        'validated geometry/transport and veto/multiple-scatter transfer'],
    'detector_research': ['calibrated response/topology distribution',
        'selection-matched control data and transfer uncertainty'],
}

class ResearchSpec(Strict):
    external_states: str = Field(min_length=1, max_length=1000)
    source_model: str = Field(min_length=1, max_length=1500)
    amplitude_or_process: str = Field(min_length=1, max_length=2500)
    required_inputs: tuple[str, ...] = Field(min_length=1, max_length=12)

class Explanation(Strict):
    name: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    mechanism: Literal['known_background', 'dm_nuclear', 'neutrino_scattering',
        'source_driven_dark', 'neutron_transport', 'detector_research']
    scenario: Scenario = 'reference'
    rationale: str = Field(min_length=1, max_length=2000)
    companion_prediction: str = Field(min_length=1, max_length=2000)
    next_test: str = Field(min_length=1, max_length=2000)
    amplitude: FCandidate | None = None
    research: ResearchSpec | None = None

    @model_validator(mode='after')
    def check_payload(self):
        if self.mechanism == 'dm_nuclear':
            if self.amplitude is None or self.research is not None:
                raise ValueError('DM requires FCandidate only')
            if self.amplitude.halo != Halo():
                raise ValueError('Changed source requires source_driven_dark and a new validated evaluator')
        elif self.mechanism == 'known_background':
            if self.amplitude is not None or self.research is not None:
                raise ValueError('Known backgrounds use registered response scenarios, not a DM amplitude')
        elif self.research is None or self.amplitude is not None or self.scenario != 'reference':
            raise ValueError('Novel processes require research metadata; cannot borrow a DM/scenario score')
        return self

    @property
    def identity(self):
        return digest(dict(mechanism=self.mechanism, scenario=self.scenario,
            amplitude=self.amplitude.identity if self.amplitude else None,
            research=self.research.model_dump(mode='json') if self.research else None))

class ExplanationProposal(Strict):
    round: int = Field(ge=1, le=10, strict=True)
    memory_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    strategy: str = Field(min_length=1, max_length=4000)
    candidates: tuple[Explanation, ...] = Field(min_length=1, max_length=4)

    @model_validator(mode='after')
    def unique(self):
        if len({c.name for c in self.candidates}) != len(self.candidates):
            raise ValueError('Repeated names')
        return self

class ExplanationConfig(Strict):
    analysis_id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    provider: ProviderConfig = ProviderConfig(kind='assistant_file')
    max_rounds: int = Field(default=3, ge=1, le=4, strict=True)
    candidates_per_round: int = Field(default=4, ge=1, le=4, strict=True)
    max_profile_calls: int = Field(default=80, ge=1, le=80, strict=True)
    max_total_reserved_evaluations: int = Field(default=400000, ge=1, le=400000, strict=True)
    max_physics_calls: int = Field(default=16, ge=1, le=16, strict=True)
    max_polynomial_degree: int = Field(default=8, ge=0, le=16, strict=True)
    complexity_weight: float = Field(default=.15, ge=0, le=10)
    extra_parameter_weight: float = Field(default=2., ge=0, le=10)

    @model_validator(mode='after')
    def offline(self):
        if self.provider.kind == 'openai_responses':
            raise ValueError('Live explanation API calls are not authorized/enabled')
        return self

def reward_terms(hypothesis, nll, reference_nll, complexity_weight=.15, parameter_weight=2.):
    extra = SCENARIOS[hypothesis.scenario]['extra'] + int(hypothesis.mechanism == 'dm_nuclear')
    amplitude = hypothesis.amplitude.complexity()['score'] if hypothesis.amplitude else 0
    complexity = amplitude + int(hypothesis.scenario != 'reference')
    improvement = 2*(reference_nll-nll)
    return dict(likelihood_improvement=improvement, canonical_complexity=complexity,
        extra_fitted_parameters=extra, complexity_penalty=complexity_weight*complexity,
        parameter_penalty=parameter_weight*extra,
        reward=improvement-complexity_weight*complexity-parameter_weight*extra,
        reward_kind='scheduling_heuristic_not_significance_or_model_probability')
