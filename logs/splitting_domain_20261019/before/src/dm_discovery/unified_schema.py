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
from .mass_domain import MASS_MIN_GEV, MASS_MAX_GEV

FAMILIES = {'scalar': ScalarSpace, 'fermion_local': FermionSpace,
            'fermion': FCandidate, 'vector': VectorSpace}
SPINS = {'scalar': 0., 'fermion_local': .5, 'fermion': .5, 'vector': 1.}


class Coordinate(Strict):
    path: str = Field(min_length=1, max_length=250)
    lower: float
    upper: float
    scale: Literal['linear', 'log10'] = 'linear'

    @model_validator(mode='before')
    @classmethod
    def default_mass_scale(cls, data):
        if isinstance(data, dict) and data.get('path') == 'mass_GeV' and 'scale' not in data:
            return dict(data, scale='log10')
        return data

    @model_validator(mode='after')
    def bounds(self):
        if self.lower >= self.upper or (self.scale == 'log10' and self.lower <= 0):
            raise ValueError('Finite ordered coordinate bounds required')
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
    amplitude_json: str = Field(min_length=2, max_length=50000)
    rationale: str = Field(min_length=1, max_length=2500)
    coordinates: tuple[Coordinate, ...] = Field(default=(), max_length=32)
    normalization: Literal['profiled_amplitude', 'fixed_particle'] = 'profiled_amplitude'

    def card(self):
        return FAMILIES[self.family].model_validate(strict_json(self.amplitude_json))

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
        data = c.model_dump(mode='json')
        for x in self.coordinates:
            if not allowed_path(x.path):
                raise ValueError('Coordinate is not an approved amplitude parameter: ' + x.path)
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
                if not -400 <= x.lower < x.upper <= 400:
                    raise ValueError('Splitting interval outside implemented domain')
                if c.delta_keV == 0 or (c.delta_keV > 0 and x.lower <= 0) or (c.delta_keV < 0 and x.upper >= 0):
                    raise ValueError('Choose elastic/endo/exothermic discretely; DE cannot change species branch')
        return self

    @property
    def identity(self):
        return digest(dict(family=self.family, card=self.card().identity,
                           coordinates=[x.model_dump() for x in self.coordinates], normalization=self.normalization))

    def optimizer_coordinates(self):
        d = self.card().model_dump(mode='json'); initial=[]; bounds=[]
        for p in self.coordinates:
            obj, key = leaf(d, p.path); transform = math.log10 if p.scale == 'log10' else float
            initial.append(transform(obj[key])); bounds.append((transform(p.lower), transform(p.upper)))
        return initial, bounds

    def at(self, values):
        if len(values) != len(self.coordinates):
            raise ValueError('Coordinate dimension mismatch')
        d = copy.deepcopy(self.card().model_dump(mode='json'))
        for p, value in zip(self.coordinates, values):
            obj, key = leaf(d, p.path)
            if p.scale == 'log10':
                # Preserve the exact serialized seed and interval endpoints;
                # exp(log(x)) otherwise perturbs identities and may cross bounds.
                anchors = (obj[key], p.lower, p.upper)
                coordinate_value = float(value)
                if not math.isfinite(coordinate_value) or not math.log10(p.lower)-1e-14 <= coordinate_value <= math.log10(p.upper)+1e-14:
                    raise ValueError('Optimizer left coordinate bounds')
                value = next((a for a in anchors if coordinate_value == math.log10(a)), None)
                if value is None:
                    value = 10**coordinate_value
            value = float(value)
            if not math.isfinite(value) or not p.lower*(1-1e-14) - 1e-12 <= value <= p.upper*(1+1e-14) + 1e-12:
                raise ValueError('Optimizer left coordinate bounds')
            obj[key] = value
        return FAMILIES[self.family].model_validate(d)


class UnifiedProposal(Strict):
    round: int = Field(ge=1, le=500)
    memory_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    strategy: str = Field(min_length=1, max_length=4000)
    candidates: tuple[UnifiedCandidate, ...] = Field(min_length=1, max_length=4)

    @model_validator(mode='after')
    def distinct(self):
        if len({x.id for x in self.candidates}) != len(self.candidates):
            raise ValueError('Repeated candidate ids')
        return self


class UnifiedConfig(Strict):
    analysis_id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    provider: ProviderConfig = ProviderConfig(kind='mock', max_output_tokens=4096, max_context_bytes=300000)
    max_rounds: int = Field(default=5, ge=1, le=500)
    candidates_per_round: int = Field(default=1, ge=1, le=4)
    de_population: int = Field(default=5, ge=5, le=32)
    de_generations: int = Field(default=1, ge=0, le=20)
    max_de_calls: int = Field(default=80, ge=1, le=20000)
    max_physics_calls: int = Field(default=100, ge=1, le=20000)
    max_profile_calls: int = Field(default=250, ge=1, le=60003)
    max_profile_evaluations: int = Field(default=5000, ge=50, le=10000)
    max_total_reserved_evaluations: int = Field(default=1250000, ge=50, le=300015000)
    complexity_weight: float = Field(default=.05, ge=0, le=10)
    max_polynomial_degree: int = Field(default=8, ge=0, le=16)
    seed: int = Field(default=20261018, ge=0, le=2**31-1)
    background: Literal['neutron_tagged'] = 'neutron_tagged'
    unitarity: UnitarityPolicy = Field(default_factory=UnitarityPolicy)


def parse_proposal(text, context, config):
    p = UnifiedProposal.model_validate(strict_json(text))
    if p.round != context['round'] or p.memory_hash != context['memory_hash']:
        raise ValueError('Stale round or memory hash')
    if len(p.candidates) > config.candidates_per_round:
        raise ValueError('Proposal exceeds candidate budget')
    for item in p.candidates:
        for coordinate in item.coordinates:
            if coordinate.path == 'mass_GeV' and coordinate.scale != 'log10':
                raise ValueError('Current mass search requires scale=log10; explicit linear coordinates are historical-only')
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
