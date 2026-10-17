"""Atmospheric spectra in the unchanged measured-EC LZ likelihood.

Free spectral-band yields are a permissive diagnostic, not a measured flux
uncertainty model. All energy bands retain their full elastic recoil spectra.
"""
import numpy as np
from .lz_ec_measured import MeasuredLikelihood, normalized
from .schemas import digest

VERSION = 'lz-atmospheric-paired-1.0.0'


class AtmosphericLikelihood(MeasuredLikelihood):
    def __init__(self, *args, atmospheric_tensors, raw_science_yields,
                 free_bands=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.atmospheric_tensors = list(atmospheric_tensors)
        self.atmospheric_yields = np.asarray(raw_science_yields, float)
        if (len(self.atmospheric_tensors) != len(self.atmospheric_yields) or
            np.any(self.atmospheric_yields <= 0)):
            raise ValueError('Positive, matched atmospheric spectra/yields required')
        self.free_bands = free_bands
        if free_bands:
            if 'atmospheric_NR' in self.spec.auxiliary.names:
                raise ValueError('Free spectrum must not retain a second flux constraint')
            old = len(self.names)
            self.names += tuple(f'atmo_band_{i}_count' for i in range(len(self.atmospheric_tensors)))
            self.index = {n: i for i, n in enumerate(self.names)}
            k = len(self.names)-old
            self.lower = np.r_[self.lower, np.zeros(k)]
            self.upper = np.r_[self.upper, np.full(k, 100.)]
            self.initial = np.r_[self.initial, self.atmospheric_yields]
            self.F = np.pad(self.F, ((0, 0), (0, k)))
        elif len(self.atmospheric_tensors) != 1:
            raise ValueError('Fixed-flux branch needs one combined spectrum')
        self.likelihood_hash = digest(dict(parent=self.likelihood_hash,
            atmospheric_version=VERSION, free_bands=free_bands,
            yields=self.atmospheric_yields.tolist(),
            tensors=[digest(t.coefficients.tolist()) for t in self.atmospheric_tensors]))

    def prediction(self, x):
        mu, jac, components = super().prediction(x)
        # Remove the legacy atmospheric term and all its derivatives, including
        # gain derivatives. Compute that derivative exactly from its old shape.
        p = len(x)
        gains = x[[self.index['gain1_z'], self.index['gain2_z']]]
        v, dv = self.bank['ordinary'].evaluate(gains)
        k = self.bank['ordinary_keys'].index('atmo')
        shape, dshape = normalized(v[k], dv[:, k])
        j = self.index['atmospheric_NR']
        c = next(c for c in self.spec.components if c.name == 'atmospheric_NR')
        if c.fractions:
            raise ValueError('Atmospheric transfer requires explicit implementation')
        old = components.pop('atmospheric_NR')
        mu -= old
        for sample in self.spec.samples:
            sl = self.base.slices[sample.name]
            scale = sum(c.expected_counts[sample.name])
            if sample.name not in ('science', 'prompt', 'delayed'):
                if scale != 0:
                    raise ValueError('Unimplemented atmospheric control selection')
                continue
            jac[sl, j] -= scale*shape.ravel()
            for axis, name in enumerate(('gain1_z', 'gain2_z')):
                jac[sl, self.index[name]] -= x[j]*scale*dshape[axis].ravel()
        nominal_science = sum(c.expected_counts['science'])
        for k, tensor in enumerate(self.atmospheric_tensors):
            v, dv = tensor.evaluate(gains)
            shape, dshape = normalized(v, dv)
            n = f'atmo_band_{k}_count' if self.free_bands else 'atmospheric_NR'
            idx = self.index[n]
            scale = 1. if self.free_bands else self.atmospheric_yields[k]
            cv = np.zeros_like(mu)
            for sample in self.spec.samples:
                sl = self.base.slices[sample.name]
                if sample.name not in ('science', 'prompt', 'delayed'):
                    continue
                transfer = sum(c.expected_counts[sample.name])/nominal_science
                cv[sl] = x[idx]*scale*transfer*shape.ravel()
                jac[sl, idx] += scale*transfer*shape.ravel()
                for axis, name in enumerate(('gain1_z', 'gain2_z')):
                    jac[sl, self.index[name]] += x[idx]*scale*transfer*dshape[axis].ravel()
            mu += cv
            components[f'atmospheric_band_{k}'] = cv
        return mu, jac, components

    def profile(self, fixed=None, **kwargs):
        fixed = dict(fixed or {})
        if self.free_bands:
            fixed['atmospheric_NR'] = 1.  # removed compatibility slot, not a fitted parameter
        return super().profile(fixed, **kwargs)
