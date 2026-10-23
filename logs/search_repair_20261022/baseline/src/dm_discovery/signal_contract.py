"""Stable boundary: amplitude/UV/NR theories -> rates -> selected counts.

An amplitude is NOT a likelihood input. Upstream must supply isotope/velocity
integrated rates, including interference, as bin-averaged dR/dER in kg/day/keV.
The detector response is a probability per true-energy bin averaged under the
declared within-bin convention. Exposure, energy width and efficiency enter once.
"""
from typing import Literal
import numpy as np
from pydantic import Field, model_validator, field_validator

from .schemas import Strict, digest
from .joint_likelihood import _number, _vector, _identifier


def edges(value):
    a = _vector(value, 'Bin edges')
    if len(a) < 2 or any(y <= x for x, y in zip(a, a[1:])):
        raise ValueError('At least two strictly increasing finite edges required')
    return a


class RecoilPrediction(Strict):
    model_id: str
    target_id: str
    origin: Literal['amplitude', 'lagrangian', 'nr_eft', 'synthetic']
    true_energy_edges_keV: tuple[float, ...]
    differential_rate: tuple[float, ...]
    units: Literal['events_per_kg_day_keV']
    within_bin_convention: Literal['piecewise_constant_differential_rate']
    # This must include BOTH low- and high-energy tails, not merely the final bin.
    outside_rate_per_kg_day: float = Field(ge=0)
    outside_support_evidence: str
    physics_metadata: dict

    _ids = field_validator('model_id', 'target_id', 'outside_support_evidence', mode='before')(_identifier)
    _edges = field_validator('true_energy_edges_keV', mode='before')(edges)

    @field_validator('differential_rate', mode='before')
    @classmethod
    def nonnegative(cls, v):
        a = _vector(v, 'Differential rate')
        if any(x < 0 for x in a): raise ValueError('Negative rate; no absolute value or clipping')
        return a

    @field_validator('outside_rate_per_kg_day', mode='before')
    @classmethod
    def finite(cls, v): return _number(v, 'Outside rate')

    @model_validator(mode='after')
    def shape(self):
        if self.true_energy_edges_keV[0] < 0 or len(self.differential_rate)+1 != len(self.true_energy_edges_keV):
            raise ValueError('Rate bins must match nonnegative true-energy edges')
        # Also verifies that metadata is strict finite JSON, not executable code.
        import json
        json.dumps(self.physics_metadata, allow_nan=False)
        return self


class SelectedResponse(Strict):
    response_id: str
    target_id: str
    provenance: str
    quality: Literal['synthetic', 'approximate_recast']
    true_energy_edges_keV: tuple[float, ...]
    exposure_kg_day: float = Field(gt=0)
    probability_by_sample: dict[str, tuple[tuple[float, ...], ...]]
    selection_ids: dict[str, str]
    binning_ids: dict[str, str]
    convention: Literal['probability_including_selection_excluding_exposure']
    energy_average: Literal['uniform_within_true_energy_bin']
    sample_independence: Literal['exclusive_categories_of_same_exposure']

    _ids = field_validator('response_id', 'target_id', 'provenance', mode='before')(_identifier)
    _edges = field_validator('true_energy_edges_keV', mode='before')(edges)

    @field_validator('exposure_kg_day', mode='before')
    @classmethod
    def finite(cls, v): return _number(v, 'Exposure')

    @field_validator('probability_by_sample', mode='before')
    @classmethod
    def matrices(cls, v):
        if not isinstance(v, dict) or not v: raise ValueError('Response samples required')
        return {_identifier(k): tuple(_vector(row, 'Response probabilities') for row in rows)
                for k, rows in v.items()}

    @model_validator(mode='after')
    def valid_response(self):
        n = len(self.true_energy_edges_keV)-1; total = np.zeros(n)
        if set(self.probability_by_sample) != set(self.selection_ids) or set(self.selection_ids) != set(self.binning_ids):
            raise ValueError('Response identities must cover all samples')
        for k, rows in self.probability_by_sample.items():
            _identifier(self.selection_ids[k]); _identifier(self.binning_ids[k])
            a = np.array(rows)
            if a.ndim != 2 or not len(a) or a.shape[1] != n or np.any(a < 0) or np.any(a > 1):
                raise ValueError('Response is a nonnegative reco-bin by true-bin probability matrix')
            total += a.sum(axis=0)
        if np.any(total > 1+1e-12):
            raise ValueError('Exclusive response probabilities exceed one; efficiency counted twice or samples overlap')
        return self


def fold_prediction(prediction: RecoilPrediction, response: SelectedResponse):
    p = RecoilPrediction.model_validate(prediction.model_dump(mode='python'))
    r = SelectedResponse.model_validate(response.model_dump(mode='python'))
    if p.target_id != r.target_id:
        raise ValueError('Theory target/isotope mixture does not match detector response')
    if p.true_energy_edges_keV != r.true_energy_edges_keV:
        raise ValueError('Energy grids differ: no implicit interpolation/extrapolation')
    base = dict(model_id=p.model_id, prediction_hash=digest(p.model_dump(mode='json')),
                response_hash=digest(r.model_dump(mode='json')), selection_ids=r.selection_ids,
                binning_ids=r.binning_ids, response_quality=r.quality,
                count_convention='bin_integrated_counts_exposure_and_selection_applied_once')
    if p.outside_rate_per_kg_day > 0:
        return dict(**base, status='response_unsupported', expected_counts=None,
                    outside_true_counts=p.outside_rate_per_kg_day*r.exposure_kg_day,
                    reason='Nonzero true rate outside response support; absent response is not zero efficiency')
    with np.errstate(over='raise', invalid='raise'):
        true = np.array(p.differential_rate)*np.diff(p.true_energy_edges_keV)*r.exposure_kg_day
        counts = {k: (np.array(a)@true).tolist() for k, a in r.probability_by_sample.items()}
    if not np.all(np.isfinite(true)) or any(not np.all(np.isfinite(a)) for a in counts.values()):
        raise ValueError('Nonfinite folded counts')
    return dict(**base, status='supported', expected_counts=counts, outside_true_counts=0.)


def signal_component(folded, samples, *, observations_kind, normalization='signal_strength'):
    """Reject missing domains, mismatched cuts/grids and synthetic-response reuse."""
    from .experiment_likelihood import CountComponent
    if folded['status'] != 'supported': raise ValueError('Cannot score unsupported detector response')
    if observations_kind == 'real' and folded['response_quality'] == 'synthetic':
        raise ValueError('Synthetic response cannot score real observations')
    if set(folded['expected_counts']) != {s.name for s in samples}: raise ValueError('Sample set mismatch')
    for s in samples:
        if folded['selection_ids'][s.name] != s.selection_id or folded['binning_ids'][s.name] != s.binning_id:
            raise ValueError('Signal selection/binning does not match observed sample')
        if len(folded['expected_counts'][s.name]) != len(s.counts): raise ValueError('Signal bin mismatch')
    return CountComponent(name='signal', normalization=normalization, expected_counts=folded['expected_counts'],
                          source='prediction:'+folded['prediction_hash']+';response:'+folded['response_hash'])


def histogram_observations(events, x_edges, y_edges):
    """Explicit 2-D binning; never discard events outside a proposed rectangle."""
    x = np.array(edges(x_edges)); y = np.array(edges(y_edges)); e = np.asarray(events, float)
    if e.ndim != 2 or e.shape[1] != 2 or not np.all(np.isfinite(e)):
        raise ValueError('Events must be finite (S1c, log10 S2c) pairs')
    if np.any(e[:, 0] < x[0]) or np.any(e[:, 0] > x[-1]) or np.any(e[:, 1] < y[0]) or np.any(e[:, 1] > y[-1]):
        raise ValueError('Proposed binning drops observed events; define a separate audited selection')
    h = np.histogram2d(e[:, 0], e[:, 1], bins=(x, y))[0]
    return dict(counts=h.astype(int).ravel(order='C').tolist(),
                binning_id=digest({'x': x.tolist(), 'y': y.tolist(), 'order': 'C',
                                   'coordinates': 'S1c_phd_log10S2c_phd', 'last_edge': 'inclusive'}))
