"""XENON1T's released NR likelihood, with its fixed per-bin reference.

Lik means likelihood; NLL = -log(Lik). These are not Lagrangian densities.
The published entries are q_r = -2 log(profile Lik / binwise best Lik).
See arXiv:2210.07231 equations 17--19. No model-specific re-zeroing here.
"""
from pathlib import Path
import hashlib
import json
import math

import numpy as np
from scipy.special import xlogy

from .schemas import digest

XENON_VERSION = "xenon1t-binwise-fixed-reference-1.0.0"
COMMIT = "e4632582c5e17187c29f04f8bede7ed09c10c79d"
FILES = {
    "XENON1T_binwise_NR_MM.json": "11f03bf7841f0839292c183f3899efce5b540006eb57dafa343d9f0e00d2e831",
    "XENON1T_binwise_NR_LL.json": "26428ceb75979330af26d9fdf34668a5eaa54c49e9b4a373f37028589f48b5b3",
}


class ResponseDomainError(ValueError):
    """Missing response/table coverage, never a physical exclusion."""


def unknown_background_nll(observed, signal):
    """Profile Pois(n | s+b), b>=0, relative to the saturated model.

    Only applicable to complete, fixed, disjoint bins with matching signal
    selection. This helper does not establish any experimental data contract.
    """
    n, s = np.asarray(observed, float), np.asarray(signal, float)
    if (n.shape != s.shape or not np.isfinite(n).all() or not np.isfinite(s).all()
            or np.any(n < 0) or np.any(n != np.floor(n)) or np.any(s < 0)):
        raise ValueError("Expected integer counts and finite nonnegative signal")
    excess = s > n
    return float(np.sum(s[excess] - n[excess]
                       + xlogy(n[excess], n[excess] / s[excess])))


class Xenon1TLikelihood:
    """Read only the hash-pinned real SR branch, never the nT toy branch."""

    def __init__(self, root):
        self.directory = (Path(root) / "data/acquisition_round5_xenon/source" /
            ("xenon1t_approximate_nuclear_recoil_likelihood-" + COMMIT) /
            "xe_likelihood/data/xe1t_nr_1ty_result")
        data = {}
        for name, expected in FILES.items():
            payload = (self.directory / name).read_bytes()
            if hashlib.sha256(payload).hexdigest() != expected:
                raise ValueError("XENON1T release integrity mismatch: " + name)
            data[name] = json.loads(payload)
        mm, ll = (data[n] for n in FILES)
        def edges(axis):
            return np.round(np.linspace(axis['low_edge'], axis['high_edge'], axis['N']), 6)
        self.true_edges = edges(mm['Xedges'])
        self.observed_edges = edges(mm['Yedges'])
        self.signals = (edges(ll['Yedges'])[:-1] + edges(ll['Yedges'])[1:]) / 2
        self.matrix = np.asarray(mm['Z']['Data']['0'], float)
        self.q = np.asarray(ll['Z']['Data']['0'], float)
        if (self.matrix.shape != (277, 80) or self.q.shape != (80, 101)
                or not np.array_equal(self.observed_edges, edges(ll['Xedges']))
                or not np.isfinite(self.matrix).all() or np.any(self.matrix < 0)
                or np.any(self.matrix.sum(axis=1) > 1 + 1e-12)
                or not np.isfinite(self.q).all() or self.signals[0] != 0
                or self.signals[-1] != 3):
            raise ValueError("Unexpected release axes, dimensions or probabilities")
        self.zero_reference = self.q[:, 0].copy()
        self.max_nll_slope = float(np.max(np.abs(np.diff(self.q, axis=1) /
                                                np.diff(self.signals))) / 2)
        self.dataset_hash = digest(FILES)

    def fold(self, true_counts):
        counts = np.asarray(true_counts, float)
        if counts.shape != (277,) or not np.isfinite(counts).all() or np.any(counts < 0):
            raise ValueError("277 nonnegative true-bin expected counts required")
        # Matrix orientation is true x reconstructed, and includes efficiency.
        return counts @ self.matrix

    def nll(self, expected):
        s = np.asarray(expected, float)
        if s.shape != (80,) or not np.isfinite(s).all() or np.any(s < 0):
            raise ValueError("80 finite nonnegative signal expectations required")
        if np.any(s > self.signals[-1]):
            raise ResponseDomainError("Signal expectation exceeds released 3 events/bin grid")
        return float(sum(np.interp(v, self.signals, row) - zero
                         for v, row, zero in zip(s, self.q, self.zero_reference)) / 2)

    def missing_response_bound(self, expected, outside_true_count):
        """Worst-case |delta NLL| for *any* omitted migration probability.

        Omitted selected counts sum to <= omitted true counts, since each
        recoil passes with probability <=1. The piecewise-linear table is
        Lipschitz with max_nll_slope. All possible added counts must stay in
        its published domain. No extrapolation or invented tail response.
        """
        s = np.asarray(expected, float)
        if (s.shape != (80,) or not np.isfinite(s).all() or np.any(s < 0)
                or not math.isfinite(outside_true_count) or outside_true_count < 0):
            raise ValueError("Invalid signal/omitted count")
        if np.any(s + outside_true_count > self.signals[-1]):
            return None
        return float(outside_true_count * self.max_nll_slope)

    def profile(self, expected_reference, lz_count, lz_intensity, mode,
                strength_upper, delta_nll_level=1.35):
        """Exact bounded 1D profile of linearly interpolated published tables.

        On each common-strength interval the external NLL is affine. The
        assumed one-event NLL adds a*A_LZ - log(a) - log(h_LZ); its only
        interior stationary point is a=1/(A_LZ+external slope).
        Shape-only uses vertices and permits a=0 as a limiting conditional
        density, never as an explanation of the observed candidate.
        """
        ref = np.asarray(expected_reference, float)
        if (ref.shape != (80,) or not np.isfinite(ref).all() or np.any(ref < 0)
                or not all(math.isfinite(v) and v > 0 for v in
                           (lz_count, lz_intensity, strength_upper, delta_nll_level))):
            raise ValueError("Invalid profile inputs")
        if mode not in ('conditional_candidate', 'assumed_one_event_benchmark'):
            raise ValueError("Unknown LZ likelihood mode")
        table_upper = math.inf if ref.max() == 0 else self.signals[-1] / ref.max()
        upper = min(strength_upper, table_upper)
        knots = np.unique(np.r_[0., upper, *[self.signals / v for v in ref if v > 0]])
        knots = knots[(knots >= 0) & (knots <= upper)]
        external = np.zeros_like(knots)
        for v, row, zero in zip(ref, self.q, self.zero_reference):
            external += (np.interp(knots * v, self.signals, row) - zero) / 2
        slopes = np.diff(external) / np.diff(knots)
        shape = math.log(lz_count) - math.log(lz_intensity)
        if mode == 'conditional_candidate':
            points, ext = knots, external
            lz = np.full_like(points, shape)
        else:
            derivative_offset = lz_count + slopes
            roots = np.divide(1., derivative_offset, out=np.full_like(slopes, np.inf),
                              where=derivative_offset > 0)
            inside = (roots > knots[:-1]) & (roots < knots[1:])
            points = np.r_[knots[1:], roots[inside]]
            ext = np.r_[external[1:], external[:-1][inside]
                        + slopes[inside] * (roots[inside] - knots[:-1][inside])]
            lz = points * lz_count - np.log(points) - math.log(lz_intensity)
        nll = lz + ext
        i = int(np.argmin(nll))
        # External-only likelihood-level supremum, including disconnected sets.
        level = float(external.min() + delta_nll_level)
        allowed = list(knots[external <= level])
        for left, right, fl, fr in zip(knots[:-1], knots[1:], external[:-1], external[1:]):
            if (fl - level) * (fr - level) < 0:
                allowed.append(float(left + (level - fl) * (right - left) / (fr - fl)))
        a_level = float(max(allowed))
        truncated = a_level >= upper * (1 - 1e-12)
        a = float(points[i])
        return dict(strength=a, nll=float(nll[i]), lz_nll=float(lz[i]),
            xenon_nll=float(ext[i]), shape_nll=shape, mu_lz=a*lz_count,
            mu_xenon_table=float(a*ref.sum()), profile_candidates=len(points),
            strength_at_search_bound=bool(a >= strength_upper*(1-1e-10)),
            strength_at_table_bound=bool(math.isfinite(table_upper) and a >= table_upper*(1-1e-10)),
            external_level=dict(delta_nll=delta_nll_level, confidence_level=None,
                reference='external minimum at fixed physical shape', strength=a_level,
                mu_lz=a_level*lz_count, status='not_bracketed' if truncated else 'bracketed',
                endpoint='coupling_search_bound' if strength_upper <= table_upper else 'published_table_bound'),
            zero_strength_is_lz_explanation=False)
