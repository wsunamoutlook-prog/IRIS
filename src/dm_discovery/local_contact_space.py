"""Finite d<=8 local Dirac contact coordinates, with exact tensor relations.

This expands construction, NOT the nuclear-scoring registration. Reductions use
only antisymmetry, commuting momentum factors and dummy-index relabeling. No
sampled rank, on-shell fit, Fierz identity or mass-dependent division is used to
remove a term. Thus the quotient is deliberately redundant, not an SCT basis.
"""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import permutations, product
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from .amplitude_space import ContactTerm, RANK, contact_generators
from .amplitude_numerics import NumericalAmplitudeError
from .bootstrap_f import CorrelatedF, CoupledContact, HermitianTwoState, FactorizedScalar
from .schemas import Strict, digest

VERSION = 'dirac-local-contact-catalog-d8-1'
H_FIELDS = ('diagonal_1', 'diagonal_2', 'transition_real', 'transition_imag')


def _parity(indices):
    return (-1)**sum(a > b for i, a in enumerate(indices) for b in indices[i+1:])


def canonical_tensor(tensor):
    """Return (representative, sign), meaning tensor = sign * representative.

    (None, 0) is an algebraically antisymmetric zero, not a numerical zero.
    Scalar dressing and momentum count are preserved, so coefficient units and
    derivative grade are unchanged by every relation.
    """
    t = ContactTerm.model_validate(tensor.model_dump())
    if t.h != 1.:
        raise ValueError('Put coefficients in species matrices, not tensor.h')
    a, b = RANK[t.left], RANK[t.right]
    start = a+b
    n = start+len(t.momenta)
    swaps = [(0, 1)] if t.left == 'T' else []
    if t.right == 'T':
        swaps.append((a, a+1))
    ordered_momenta = tuple(sorted(t.momenta))
    forms = {}
    for switches in product((False, True), repeat=len(swaps)):
        for order in permutations(range(len(t.momenta))):
            if tuple(t.momenta[j] for j in order) != ordered_momenta:
                continue
            mapping = list(range(n))
            sign = 1
            for active, (i, j) in zip(switches, swaps):
                if active:
                    mapping[i], mapping[j] = mapping[j], mapping[i]
                    sign *= -1
            for new, old in enumerate(order):
                mapping[start+old] = start+new
            pairs = tuple(sorted(tuple(sorted((mapping[i], mapping[j]))) for i, j in t.pairs))
            epsilon = tuple(mapping[i] for i in t.epsilon)
            sign *= _parity(epsilon)
            key = (pairs, tuple(sorted(epsilon)))
            forms.setdefault(key, set()).add(sign)
    if any(len(signs) == 2 for signs in forms.values()):
        return None, 0
    pairs, epsilon = min(forms)
    rep = ContactTerm(left=t.left, right=t.right, momenta=ordered_momenta,
                      pairs=pairs, epsilon=epsilon, s_power=t.s_power, t_power=t.t_power)
    return rep, next(iter(forms[(pairs, epsilon)]))


def tensor_id(tensor):
    return 'c_' + digest(tensor.model_dump(mode='json'))


@lru_cache(maxsize=3)
def catalog(max_dimension=8):
    if type(max_dimension) is not int or max_dimension not in (6, 7, 8):
        raise ValueError('This finite catalog supports d_op=6,7,8 only')
    entries = {}
    for t in contact_generators():
        if t.operator_dimension > max_dimension:
            continue
        rep, sign = canonical_tensor(t)
        if sign:
            entries[tensor_id(rep)] = rep
    return tuple(sorted(entries.items(), key=lambda row:(row[1].operator_dimension, row[0])))


def raw_relations(max_dimension=8):
    known = dict(catalog(max_dimension))
    rows = []
    for index, t in enumerate(contact_generators()):
        if t.operator_dimension > max_dimension:
            continue
        rep, sign = canonical_tensor(t)
        key = tensor_id(rep) if sign else None
        if sign and key not in known:
            raise AssertionError('Lost generator in exact quotient')
        rows.append(dict(raw_index=index, dimension=t.operator_dimension,
                         tensor=t.model_dump(mode='json'), representative_id=key,
                         sign=sign, relation='tensor_antisymmetry_and_relabeling'))
    return rows


class ContactCoordinate(Strict):
    generator_id: str
    proton: HermitianTwoState = HermitianTwoState()
    neutron: HermitianTwoState = HermitianTwoState()


class LocalContactCandidate(Strict):
    version: Literal['dirac-local-contact-catalog-d8-1'] = VERSION
    max_dimension: Literal[6, 7, 8] = 8
    masses_GeV: tuple[float, float]
    target_mass_GeV: float = Field(default=.93891875434, gt=0)
    reference_GeV: float = Field(default=1., gt=0)
    coordinates: tuple[ContactCoordinate, ...] = Field(default=(), max_length=714)
    # Preserve existing factorized pole/cut constructions without broadening them.
    poles: tuple[FactorizedScalar, ...] = Field(default=(), max_length=8)

    @model_validator(mode='after')
    def finite_contract(self):
        if any(m <= 0 for m in self.masses_GeV):
            raise ValueError('Positive external masses required')
        ids = [c.generator_id for c in self.coordinates]
        if len(ids) != len(set(ids)):
            raise ValueError('Combine duplicate generator coefficients first')
        if any(key not in dict(catalog(self.max_dimension)) for key in ids):
            raise ValueError('Unknown generator or generator above declared dimension')
        return self

    def compile(self):
        # model_copy(update=...) is not a schema-validation boundary.
        model = type(self).model_validate(self.model_dump())
        entries = dict(catalog(model.max_dimension))
        return CorrelatedF(masses_GeV=model.masses_GeV, target_mass_GeV=model.target_mass_GeV,
                          reference_GeV=model.reference_GeV, poles=model.poles,
                          contacts=tuple(CoupledContact(tensor=entries[c.generator_id],
                              proton=c.proton, neutron=c.neutron) for c in model.coordinates))


def embed(model, max_dimension=8):
    """Embed an existing correlated construction; exact binary-rational sums.

    No unregistered term is dropped. Only proved tensor zeros or exactly zero
    sums of stored coefficients disappear. Reject overflow/underflow explicitly.
    """
    model = CorrelatedF.model_validate(model.model_dump())
    entries = dict(catalog(max_dimension))
    totals = {}
    for c in model.contacts:
        if c.tensor.operator_dimension > max_dimension:
            raise ValueError('Embedding would truncate the old amplitude')
        rep, sign = canonical_tensor(c.tensor)
        if not sign:
            continue
        key = tensor_id(rep)
        if key not in entries:
            raise ValueError('Tensor outside the declared Lorentz-contraction catalog')
        row = totals.setdefault(key, {n:{f:Fraction(0) for f in H_FIELDS} for n in ('proton','neutron')})
        for n in row:
            for f in H_FIELDS:
                row[n][f] += sign*Fraction.from_float(float(getattr(getattr(c,n),f)))
    coords = []
    for key, row in sorted(totals.items()):
        if not any(v for n in row.values() for v in n.values()):
            continue
        hs = {}
        for n, values in row.items():
            rounded = {}
            for f, v in values.items():
                try:
                    x = float(v)
                except OverflowError as exc:
                    raise NumericalAmplitudeError('Coefficient sum overflow') from exc
                if not np.isfinite(x) or (v != 0 and x == 0):
                    raise NumericalAmplitudeError('Nonzero coefficient outside binary64 range')
                rounded[f] = x
            hs[n] = HermitianTwoState(**rounded)
        coords.append(ContactCoordinate(generator_id=key, **hs))
    return LocalContactCandidate(max_dimension=max_dimension, masses_GeV=model.masses_GeV,
        target_mass_GeV=model.target_mass_GeV, reference_GeV=model.reference_GeV,
        poles=model.poles, coordinates=tuple(coords))


def legacy_embedding():
    """Structural certificate, independent of masses, kinematics and coefficients.

    Old M = G (c0 + c1*(-t/ref^2)) C; new weights H/ref^2*(t/ref^2)^v.
    Therefore H = sign * G * ref^2 * (-1)^v * c_v for each N/species entry.
    """
    from .bootstrap_adapter import REGISTERED
    from .f_matching import term
    entries = dict(catalog())
    rows = []
    for name in REGISTERED:
        for power in (0, 1):
            t = ContactTerm.model_validate(dict(term(name).model_dump(), t_power=power))
            rep, sign = canonical_tensor(t)
            key = tensor_id(rep)
            assert sign and key in entries
            rows.append(dict(name=name, t_power=power, generator_id=key,
                             tensor_sign=sign, coefficient_sign=sign*(-1)**power,
                             mapping='H = coefficient_sign * G * reference_GeV^2 * c',
                             dimensions='G: -2; H,c: 0; full amplitude: 0',
                             valid_for='arbitrary coefficients; full spin matrix identity'))
    return rows


def scope(max_dimension=8):
    entries = catalog(max_dimension)
    raw = raw_relations(max_dimension)
    return dict(version=VERSION, generic_directions=16, max_dimension=max_dimension,
        catalog_size=len(entries), counts_by_dimension=dict(Counter(t.operator_dimension for _,t in entries)),
        raw_generators=len(raw), exact_zero_raw_generators=sum(r['sign']==0 for r in raw),
        reduction='exact tensor antisymmetry and dummy-index/momentum-factor relabeling only',
        original_nine_contained=True, original_t_linear_contained=max_dimension==8,
        independent_on_shell_basis=False, complete_SCT_quotient=False,
        full_s_matrix_certificate=False, full_crossing=False,
        new_nuclear_matching=False, experimental_scoring_expanded=False,
        constraints='Hermitian species coefficients; existing finite-domain tree/cut audits required',
        source='systematic existing Lorentz-contraction ansatz, not numerical rank selection')
