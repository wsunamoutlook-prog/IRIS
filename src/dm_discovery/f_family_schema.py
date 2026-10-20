"""Finite data-only parameter correlations, not executable model expressions."""
import math
import re
from fractions import Fraction
from typing import Literal
from pydantic import Field, model_validator
from .schemas import Strict, digest


class ParameterExpression(Strict):
    op: Literal['constant', 'parameter', 'add', 'multiply', 'power']
    value: float | None = None
    name: str | None = Field(default=None, pattern=r'^[a-z][a-z0-9_]{0,23}$')
    power: int | None = Field(default=None, ge=0, le=4, strict=True)
    args: tuple['ParameterExpression', ...] = Field(default=(), max_length=8)

    @model_validator(mode='after')
    def valid(self):
        if self.op == 'constant':
            ok = self.value is not None and math.isfinite(self.value) and self.name is None and self.power is None and not self.args
        elif self.op == 'parameter':
            ok = self.name is not None and self.value is None and self.power is None and not self.args
        elif self.op == 'power':
            ok = self.power is not None and len(self.args) == 1 and self.value is None and self.name is None
        else:
            ok = len(self.args) >= 2 and self.value is None and self.name is None and self.power is None
        if not ok or self.nodes > 64 or self.degree > 4:
            raise ValueError('Invalid or over-budget parameter polynomial')
        return self

    @property
    def nodes(self): return 1 + sum(a.nodes for a in self.args)
    @property
    def degree(self):
        if self.op == 'constant': return 0
        if self.op == 'parameter': return 1
        if self.op == 'add': return max(a.degree for a in self.args)
        if self.op == 'multiply': return sum(a.degree for a in self.args)
        return self.power * self.args[0].degree
    @property
    def names(self):
        return {self.name} if self.op == 'parameter' else set().union(*(a.names for a in self.args))

    def exact(self, values):
        if self.op == 'constant': return Fraction(self.value)
        if self.op == 'parameter': return Fraction(values[self.name])
        args = [a.exact(values) for a in self.args]
        if self.op == 'add': return sum(args, Fraction(0))
        if self.op == 'power': return args[0] ** self.power
        out = Fraction(1)
        for a in args: out *= a
        return out

    def evaluate(self, values):
        from .polynomial_numerics import rounded
        return rounded(self.exact(values))

    def polynomial(self, names):
        """Exact finite polynomial; cancellation cannot invent free parameters."""
        zero=(0,)*len(names)
        def add(a,b):
            out=dict(a)
            for k,v in b.items():
                out[k]=out.get(k,Fraction(0))+v
                if not out[k]:del out[k]
            if len(out)>4096:raise ValueError('Parameter polynomial term budget exceeded')
            return out
        def mul(a,b):
            out={}
            for k,v in a.items():
                for l,w in b.items():out=add(out,{tuple(x+y for x,y in zip(k,l)):v*w})
            return out
        def walk(e):
            if e.op=='constant':return {zero:Fraction(e.value)} if e.value else {}
            if e.op=='parameter':
                key=list(zero);key[names.index(e.name)]=1;return {tuple(key):Fraction(1)}
            args=[walk(a) for a in e.args]
            if e.op=='add':
                out={}
                for a in args:out=add(out,a)
                return out
            out={zero:Fraction(1)}
            for a in (args if e.op=='multiply' else args*e.power):out=mul(out,a)
            return out
        return walk(self)

    @property
    def active_names(self):
        names=sorted(self.names);poly=self.polynomial(names)
        return {name for i,name in enumerate(names) if any(k[i] for k in poly)}


class FamilyParameter(Strict):
    name: str = Field(pattern=r'^[a-z][a-z0-9_]{0,23}$')
    lower: float
    upper: float
    seed: float
    scale: Literal['linear', 'log10'] = 'linear'

    @model_validator(mode='after')
    def bounds(self):
        if not all(math.isfinite(v) and abs(v) <= 1e6 for v in (self.lower, self.upper, self.seed)):
            raise ValueError('Finite dimensionless family parameters, absolute value <=1e6, required')
        if not self.lower <= self.seed <= self.upper or self.lower >= self.upper or (self.scale == 'log10' and self.lower <= 0):
            raise ValueError('Invalid family parameter interval')
        return self


class FamilyBinding(Strict):
    path: str = Field(max_length=250)
    expression: ParameterExpression

    @model_validator(mode='after')
    def dimensionless_target(self):
        # Native F AST coefficient leaves are dimensionless. No implicit change
        # to GeV scales, halo, dimension truncation, population or detector data.
        contact=re.fullmatch(r'(terms|blocks)\.\d+\.(proton|neutron)(_imag)?(\.args\.\d+)*\.value', self.path)
        vertex=re.fullmatch(r'exchanges\.\d+\.((dark|dark_imag)|(chi|proton|neutron|proton_out|neutron_out)\.[01])',self.path)
        if not (contact or vertex):
            raise ValueError('Family binding must target a dimensionless native F coefficient or registered three-point vertex')
        return self


class FamilyDefinition(Strict):
    name: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,63}$')
    template_json: str = Field(min_length=2, max_length=20000)
    parameters: tuple[FamilyParameter, ...] = Field(min_length=1, max_length=8)
    bindings: tuple[FamilyBinding, ...] = Field(min_length=2, max_length=32)

    @model_validator(mode='after')
    def unique(self):
        names = [p.name for p in self.parameters]
        paths = [b.path for b in self.bindings]
        used = set().union(*(b.expression.active_names for b in self.bindings))
        if len(set(names)) != len(names) or len(set(paths)) != len(paths) or used != set(names):
            raise ValueError('Unique names/targets and exactly the declared, used parameters required')
        return self

    @property
    def identity(self): return digest(self.model_dump(mode='json'))


class FamilyRuntime(Strict):
    """Persisted compiled provenance; a provider cannot authorize its own registry."""
    family_id: str = Field(pattern=r'^[0-9a-f]{64}$')
    definition: FamilyDefinition
    values: dict[str, float]

    @model_validator(mode='after')
    def valid(self):
        if self.family_id != self.definition.identity or set(self.values) != {p.name for p in self.definition.parameters}:
            raise ValueError('Family identity/parameter mismatch')
        for p in self.definition.parameters:
            if not math.isfinite(self.values[p.name]) or not p.lower <= self.values[p.name] <= p.upper:
                raise ValueError('Family value outside registered interval')
        return self


class FamilyInstance(Strict):
    id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    family_id: str = Field(pattern=r'^[0-9a-f]{64}$')
    # Parallel arrays avoid arbitrary-object keys in the strict API envelope.
    parameter_names: tuple[str, ...] = Field(max_length=8)
    parameter_values: tuple[float, ...] = Field(max_length=8)
    optimize_parameters: tuple[str, ...] = Field(max_length=8)
    rationale: str = Field(min_length=1, max_length=2500)


class FamilyReflection(Strict):
    decision: Literal['decline', 'propose']
    reason: str = Field(min_length=1, max_length=2500)
    evidence_rounds: tuple[int, ...] = Field(max_length=20)
    formula: str = Field(default='', max_length=4000)
    analytic_class: Literal['contact', 'registered_poles', 'registered_loops', 'new_primitive'] = 'contact'
    construction_json: str | None = Field(default=None, max_length=30000)
    required_support: tuple[str, ...] = Field(default=(), max_length=16)

    @model_validator(mode='after')
    def declaration(self):
        if self.decision == 'propose' and (not self.formula or not self.evidence_rounds):
            raise ValueError('Proposed F family needs an explicit formula and feedback evidence')
        if self.decision == 'decline' and self.construction_json is not None:
            raise ValueError('Decline cannot register a construction')
        return self
