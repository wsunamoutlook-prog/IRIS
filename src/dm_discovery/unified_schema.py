"""Bounded transport schema for existing amplitude spaces, not new physics.

The API envelope contains amplitude_json because the native physics schemas
contain recursive ASTs and positional tuples. Its contents are strictly parsed
and validated locally before any calculation; a JSON string is never executed.
"""
import copy
import math
import re
from typing import Literal
from pydantic import Field, model_validator
from .schemas import Strict, Halo, digest
from .agent_providers import ProviderConfig, strict_json
from .scalar_space import ScalarSpace
from .fermion_space import FermionSpace
from .f_grammar import FCandidate
from .spin_one import VectorSpace
from .unitarity_gate import UnitarityPolicy
from .f16_policy import F16PolicyConfig
from .cpl_policy import CPLPolicyConfig
from .f_family_schema import FamilyInstance, FamilyRuntime
from .mass_domain import MASS_MIN_GEV, MASS_MAX_GEV
from .splitting_domain import (DELTA_MIN_KEV, DELTA_MAX_KEV, DELTA_SCALE_KEV,
                               interval_at_mass)

FAMILIES = {'scalar': ScalarSpace, 'fermion_local': FermionSpace,
            'fermion': FCandidate, 'vector': VectorSpace}
SPINS = {'scalar': 0., 'fermion_local': .5, 'fermion': .5, 'vector': 1.}


class Coordinate(Strict):
    path: str = Field(min_length=1, max_length=250)
    lower: float
    upper: float
    scale: Literal['linear', 'log10', 'endo_fraction', 'asinh'] = 'linear'

    @model_validator(mode='before')
    @classmethod
    def default_mass_scale(cls, data):
        if isinstance(data, dict) and 'scale' not in data:
            if data.get('path') == 'mass_GeV':
                return dict(data, scale='log10')
            if data.get('path') == 'delta_keV':
                return dict(data, scale='asinh' if data.get('upper', 1) <= 0 else 'endo_fraction')
        return data

    @model_validator(mode='after')
    def bounds(self):
        if not all(math.isfinite(x) for x in (self.lower,self.upper)) or self.lower >= self.upper or (self.scale == 'log10' and self.lower <= 0):
            raise ValueError('Finite ordered coordinate bounds required')
        if self.scale in ('endo_fraction','asinh') and self.path != 'delta_keV':
            raise ValueError('Splitting transforms are only valid for delta_keV')
        if self.scale == 'endo_fraction' and self.lower < 0:
            raise ValueError('Choose a nonnegative endothermic branch interval')
        if self.scale == 'asinh' and self.upper > 0:
            raise ValueError('Choose a nonpositive exothermic branch interval')
        return self


def leaf(data, path):
    parts = path.split('.'); obj = data
    for part in parts[:-1]:
        obj = obj[int(part)] if isinstance(obj, list) and part.isdecimal() else obj[part]
    last = int(parts[-1]) if isinstance(obj, list) and parts[-1].isdecimal() else parts[-1]
    if type(obj[last]) not in (int, float):
        raise ValueError('Optimization coordinate must be an existing numeric leaf')
    return obj, last


def allowed_path(path):
    if path in ('mass_GeV', 'delta_keV'):
        return True
    # A constant AST leaf is a free dynamical coefficient, never an operator,
    # species, halo, population, dimension budget or detector parameter.
    return bool(re.fullmatch(r'(terms|blocks)\.\d+\.(proton|neutron)(_imag)?(\.args\.\d+)*\.value', path)
                or re.fullmatch(r'exchanges\.\d+\.(mass_GeV|dark|dark_imag|kappa_GeV|intermediate_GeV|second_intermediate_GeV)', path)
                or re.fullmatch(r'exchanges\.\d+\.(chi|proton|neutron|proton_out|neutron_out|intermediate_GeV)\.[01]', path))


class UnifiedCandidate(Strict):
    id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    family: Literal['scalar', 'fermion_local', 'fermion', 'vector']
    amplitude_json: str = Field(min_length=2, max_length=100000)
    rationale: str = Field(min_length=1, max_length=2500)
    # 16 pn polynomials of degree <=16 plus mass/splitting require <=546.
    coordinates: tuple[Coordinate, ...] = Field(default=(), max_length=1000)
    normalization: Literal['profiled_amplitude', 'fixed_particle'] = 'profiled_amplitude'
    family_runtime_json: str | None = Field(default=None, max_length=40000)
    sm_scenario: Literal['reference','ec_selection_split','atmospheric_free_bands','joint_SM','mssi_transfer_half','mssi_transfer_double'] | None = None

    def runtime(self):
        return None if self.family_runtime_json is None else FamilyRuntime.model_validate(strict_json(self.family_runtime_json))

    def parameter_data(self):
        d = self.card().model_dump(mode='json'); runtime = self.runtime()
        if runtime is not None: d['family_parameters'] = dict(runtime.values)
        return d

    def card(self):
        d = strict_json(self.amplitude_json); runtime = self.runtime()
        if runtime is not None:
            for b in runtime.definition.bindings:
                obj, key = leaf(d, b.path); obj[key] = b.expression.evaluate(runtime.values)
        return FAMILIES[self.family].model_validate(d)

    @model_validator(mode='after')
    def valid(self):
        c = self.card()
        if c.halo != Halo():
            raise ValueError('Shared halo is frozen')
        if len({x.path for x in self.coordinates}) != len(self.coordinates):
            raise ValueError('Duplicate optimization coordinates')
        registered = c.population.decay_model == 'pure_higgsino_W_loop'
        if registered and self.normalization != 'fixed_particle':
            raise ValueError('Registered Higgsino decay requires fixed_particle normalization')
        data = self.parameter_data(); runtime = self.runtime()
        parameters = {} if runtime is None else {p.name:p for p in runtime.definition.parameters}
        bound_paths = set() if runtime is None else {b.path for b in runtime.definition.bindings}
        for x in self.coordinates:
            if x.path.startswith('family_parameters.'):
                p = parameters.get(x.path.split('.',1)[1])
                if p is None or x.scale != p.scale or not p.lower <= x.lower < x.upper <= p.upper:
                    raise ValueError('Family coordinate must stay within its registered interval/scale')
            elif not allowed_path(x.path):
                raise ValueError('Coordinate is not an approved amplitude parameter: ' + x.path)
            if x.path in bound_paths:
                raise ValueError('DE cannot break a registered family coefficient correlation')
            if registered and x.path not in ('mass_GeV', 'delta_keV'):
                raise ValueError('Registered Higgsino gauge couplings are fixed')
            try:
                obj, key = leaf(data, x.path)
            except (IndexError,KeyError,TypeError) as exc:
                raise ValueError('Coordinate does not resolve to an existing numeric leaf: ' + x.path) from exc
            if not x.lower <= obj[key] <= x.upper:
                raise ValueError('Initial amplitude must lie inside coordinate bounds')
            if x.path == 'mass_GeV' and not MASS_MIN_GEV <= x.lower < x.upper <= MASS_MAX_GEV:
                raise ValueError('Mass interval outside implemented domain')
            if x.path == 'delta_keV':
                if not DELTA_MIN_KEV <= x.lower < x.upper <= DELTA_MAX_KEV:
                    raise ValueError('Splitting interval outside implemented domain')
                if c.delta_keV == 0 or (c.delta_keV > 0 and x.lower < 0) or (c.delta_keV < 0 and x.upper > 0):
                    raise ValueError('Choose elastic/endo/exothermic discretely; DE cannot change species branch')
                if x.scale == 'endo_fraction':
                    lo,hi=interval_at_mass(x,c.mass_GeV,c.halo)
                    if not lo <= c.delta_keV <= hi:
                        raise ValueError('Initial splitting exceeds the Xe halo threshold at its mass')
        return self

    @property
    def identity(self):
        return digest(dict(family=self.family, card=self.card().identity,
                           coordinates=[x.model_dump() for x in self.coordinates], normalization=self.normalization,
                           **({} if self.family_runtime_json is None else {'family_runtime':self.runtime().model_dump(mode='json')}),
                           **({} if self.sm_scenario is None else {'sm_scenario':self.sm_scenario})))

    def optimizer_coordinates(self):
        card=self.card();d = self.parameter_data(); initial=[]; bounds=[]
        for p in self.coordinates:
            obj, key = leaf(d, p.path)
            if p.scale == 'endo_fraction':
                lo,hi=interval_at_mass(p,card.mass_GeV,card.halo)
                initial.append((obj[key]-lo)/(hi-lo));bounds.append((0.,1.))
            else:
                transform = math.log10 if p.scale == 'log10' else (lambda x:math.asinh(x/DELTA_SCALE_KEV)) if p.scale=='asinh' else float
                initial.append(transform(obj[key])); bounds.append((transform(p.lower), transform(p.upper)))
        return initial, bounds

    def at(self, values, *, return_data=False):
        if len(values) != len(self.coordinates):
            raise ValueError('Coordinate dimension mismatch')
        original=self.card();d = copy.deepcopy(self.parameter_data())
        # Mass-dependent splitting must see the trial mass, irrespective of
        # the ordering chosen by the agent in the transport envelope.
        pairs=list(zip(self.coordinates,values))
        for p, value in sorted(pairs,key=lambda pair:pair[0].path=='delta_keV'):
            obj, key = leaf(d, p.path)
            coordinate_value=float(value)
            if not math.isfinite(coordinate_value):raise ValueError('Optimizer left coordinate bounds')
            if p.scale == 'endo_fraction':
                if not 0 <= coordinate_value <= 1:raise ValueError('Optimizer left coordinate bounds')
                lo,hi=interval_at_mass(p,d['mass_GeV'],original.halo)
                old_lo,old_hi=interval_at_mass(p,original.mass_GeV,original.halo)
                old_x=(original.delta_keV-old_lo)/(old_hi-old_lo)
                value=(original.delta_keV if d['mass_GeV']==original.mass_GeV and coordinate_value==old_x
                       else lo if coordinate_value==0 else hi if coordinate_value==1 else lo+coordinate_value*(hi-lo))
            elif p.scale in ('log10','asinh'):
                # Preserve the exact serialized seed and interval endpoints;
                # inverse transforms otherwise perturb identities/bounds.
                anchors = (obj[key], p.lower, p.upper)
                transform=math.log10 if p.scale=='log10' else lambda x:math.asinh(x/DELTA_SCALE_KEV)
                if not transform(p.lower) <= coordinate_value <= transform(p.upper):
                    raise ValueError('Optimizer left coordinate bounds')
                value = next((a for a in anchors if coordinate_value == transform(a)), None)
                if value is None:
                    value = 10**coordinate_value if p.scale=='log10' else DELTA_SCALE_KEV*math.sinh(coordinate_value)
            value = float(value)
            if not math.isfinite(value) or not p.lower-1e-12-abs(p.lower)*1e-14 <= value <= p.upper+1e-12+abs(p.upper)*1e-14:
                raise ValueError('Optimizer left coordinate bounds')
            if p.path=='delta_keV' and value==0:
                raise ValueError('Zero splitting belongs to the separate elastic/degenerate control, not a nonzero DE branch')
            obj[key] = value
        runtime=self.runtime()
        if runtime is not None:
            for b in runtime.definition.bindings:
                obj,key=leaf(d,b.path);obj[key]=b.expression.evaluate(d['family_parameters'])
        if return_data:return d
        d.pop('family_parameters',None)
        return FAMILIES[self.family].model_validate(d)

    def fitted(self, values):
        import json
        d=self.at(values,return_data=True);runtime=self.runtime()
        if runtime is not None:
            runtime=runtime.model_copy(update={'values':d.pop('family_parameters')})
        return UnifiedCandidate.model_validate(dict(self.model_dump(),amplitude_json=json.dumps(d),
            family_runtime_json=None if runtime is None else runtime.model_dump_json()))


class UnifiedProposal(Strict):
    round: int = Field(ge=1, le=500)
    memory_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    strategy: str = Field(min_length=1, max_length=4000)
    candidates: tuple[UnifiedCandidate, ...] = Field(default=(), max_length=4)
    family_candidates: tuple[FamilyInstance, ...] = Field(default=(), max_length=4)
    reflection_json: str | None = Field(default=None, max_length=40000)
    use_policy_candidate: bool = False

    @model_validator(mode='after')
    def distinct(self):
        all_items = (*self.candidates, *self.family_candidates)
        if not all_items and not self.use_policy_candidate: raise ValueError('At least one ordinary or registered-family candidate required')
        if self.use_policy_candidate and all_items: raise ValueError('Policy draw cannot be mixed with provider-selected candidates')
        if len({x.id for x in all_items}) != len(all_items):
            raise ValueError('Repeated candidate ids')
        return self


class UnifiedConfig(Strict):
    detector_response: Literal['legacy_moments','eft2024_moments'] = 'legacy_moments'
    analysis_id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    provider: ProviderConfig = ProviderConfig(kind='mock', max_output_tokens=4096, max_context_bytes=300000)
    max_rounds: int = Field(default=5, ge=1, le=500)
    candidates_per_round: int = Field(default=1, ge=1, le=4)
    de_population: int = Field(default=5, ge=5, le=32)
    de_generations: int = Field(default=1, ge=0, le=20)
    de_workers: int = Field(default=1, ge=1, le=8)
    de_updating: Literal['immediate', 'deferred'] = 'immediate'
    de_worker_timeout_seconds: float = Field(default=3600., ge=1., le=86400.)
    search_policy: Literal['off', 'quarter_exploration', 'f16_uniform_adaptive', 'three_spin_cpl'] = 'off'
    f16_policy: F16PolicyConfig = Field(default_factory=F16PolicyConfig)
    cpl_policy: CPLPolicyConfig = Field(default_factory=CPLPolicyConfig)
    family_reflection: Literal['off', 'every20'] = 'off'
    max_family_validations: int = Field(default=24, ge=0, le=24)
    max_de_calls: int = Field(default=80, ge=1, le=250000)
    max_physics_calls: int = Field(default=100, ge=1, le=250000)
    max_profile_calls: int = Field(default=250, ge=1, le=750003)
    max_profile_evaluations: int = Field(default=5000, ge=50, le=10000)
    max_total_reserved_evaluations: int = Field(default=1250000, ge=50, le=3750015000)
    search_metric: Literal['q', 'reward'] = 'q'
    complexity_weight: float = Field(default=.05, ge=0, le=10)
    max_polynomial_degree: int = Field(default=8, ge=0, le=16)
    seed: int = Field(default=20261018, ge=0, le=2**31-1)
    background: Literal['neutron_tagged'] = 'neutron_tagged'
    nuclear_response: Literal['legacy_hybrid','consistent_gcn_contacts'] = 'consistent_gcn_contacts'
    unitarity: UnitarityPolicy = Field(default_factory=UnitarityPolicy)

    @model_validator(mode='after')
    def parallel_contract(self):
        if self.de_workers > 1 and self.de_updating != 'deferred':
            raise ValueError('Parallel DE requires explicit deferred generation updates')
        if self.search_policy != 'off' and self.candidates_per_round != 1:
            raise ValueError('Exploration quota requires exactly one candidate per proposal')
        if self.family_reflection != 'off' and self.search_policy != 'quarter_exploration':
            raise ValueError('Family reflection requires the quarter-exploration quota')
        return self


def parse_proposal(text, context, config, registry=None):
    p = UnifiedProposal.model_validate(strict_json(text))
    if p.round != context['round'] or p.memory_hash != context['memory_hash']:
        raise ValueError('Stale round or memory hash')
    if p.use_policy_candidate:
        if config.search_policy not in ('f16_uniform_adaptive','three_spin_cpl'):raise ValueError('No F16/CPL coordinator draw in this policy')
        from .unified_agent import policy_module
        p=p.model_copy(update={'candidates':(policy_module(config).materialize(context['search_policy']),)})
    elif config.search_policy in ('f16_uniform_adaptive','three_spin_cpl'):
        raise ValueError('Indexed policy requires use_policy_candidate=true; provider cannot replace the draw')
    if len(p.candidates) + len(p.family_candidates) > config.candidates_per_round:
        raise ValueError('Proposal exceeds candidate budget')
    if p.family_candidates or any(c.family_runtime_json for c in p.candidates):
        from .f_family_reflection import instantiate, authorize
        if config.family_reflection == 'off': raise ValueError('Family reflection is disabled')
        registry = registry or {}
        candidates = (*p.candidates, *(instantiate(x,registry) for x in p.family_candidates))
        for c in candidates:
            if c.family_runtime_json: authorize(c,registry)
        p = p.model_copy(update={'candidates':candidates, 'family_candidates':()})
    for item in p.candidates:
        for coordinate in item.coordinates:
            if coordinate.path == 'mass_GeV' and coordinate.scale != 'log10':
                raise ValueError('Current mass search requires scale=log10; explicit linear coordinates are historical-only')
            if coordinate.path == 'delta_keV':
                required='endo_fraction' if item.card().delta_keV>0 else 'asinh'
                if coordinate.scale != required:
                    raise ValueError('Current splitting search requires scale='+required+'; other coordinates are historical-only')
        c=item.card()
        for block in getattr(c, 'terms', getattr(c, 'blocks', ())):
            for name in ('proton', 'neutron', 'proton_imag', 'neutron_imag'):
                e=getattr(block,name,None)
                if e is not None and e.degree > config.max_polynomial_degree:
                    raise ValueError('F exceeds this run polynomial degree budget')
    return p


def transport_schema():
    d=UnifiedProposal.model_json_schema()
    def visit(x):
        if isinstance(x,dict):
            x.pop('default',None)
            if x.get('type')=='object':x['required']=list(x['properties'])
            for v in x.values():visit(v)
        elif isinstance(x,list):
            for v in x:visit(v)
    visit(d)
    return d
