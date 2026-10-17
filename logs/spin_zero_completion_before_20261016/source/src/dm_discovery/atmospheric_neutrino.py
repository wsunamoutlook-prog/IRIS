"""Public tabulated atmospheric flux -> SM elastic vector-charge Xe recoil.

No Lagrangian search, tunable recoil bump, or complete neutrino transport model.
The retained nuclear channel is the ground-state weak vector charge with the
same Helm approximation as the existing DM evaluator. Axial, inelastic and
neutron-producing interactions are NOT included. Units are explicit throughout.
"""
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from .external_o1 import nuclei
from .physics import GEV2_CM2, KEV_GEV, DAY_SECONDS, helm_squared

VERSION = 'atmospheric-tabulated-elastic-vector-1.0.0'
GF = 1.1663787e-5  # GeV^-2
SIN2W = .23857   # low-energy tree-effective weak charge convention, not full EW corrections


@dataclass(frozen=True)
class Flux:
    energy_GeV: np.ndarray
    per_cm2_s_GeV: np.ndarray
    label: str

    def __post_init__(self):
        e, f = np.asarray(self.energy_GeV), np.asarray(self.per_cm2_s_GeV)
        if (e.ndim != 1 or f.shape != e.shape or len(e) < 3 or
            not np.isfinite(e).all() or not np.isfinite(f).all() or
            np.any(e <= 0) or np.any(np.diff(e) <= 0) or np.any(f <= 0)):
            raise ValueError('Positive, ordered differential flux table required')

    def value(self, energy):
        e = np.asarray(energy)
        if not np.isfinite(e).all() or np.any(e < self.energy_GeV[0]) or np.any(e > self.energy_GeV[-1]):
            raise ValueError('No unreported flux extrapolation')
        return np.exp(np.interp(np.log(e), np.log(self.energy_GeV), np.log(self.per_cm2_s_GeV)))


def load_dune(path):
    """All-direction AVERAGE /m2/s/sr/GeV -> solid-angle INTEGRAL /cm2/s/GeV.

    Sum the four production flavors. Active-flavor oscillations preserve the
    NC sum (Earth absorption neglected for this low-energy-dominated rate).
    """
    path = Path(path)
    header = path.read_text().splitlines()
    if 'cosZ =-1.00 --  1.00' not in header[0] or '(m^2 sec sr GeV)^-1' not in header[1]:
        raise ValueError('Expected documented all-direction table, not a directional block')
    a = np.loadtxt(path, skiprows=2)
    if a.shape[1] != 5 or np.any(a[:, 1:] <= 0):
        raise ValueError('Invalid flavor flux table')
    return Flux(a[:, 0], a[:, 1:].sum(axis=1)*4*np.pi/1e4, path.stem)


def minimum_energy(recoil_keV, mass_GeV):
    t = np.asarray(recoil_keV)*KEV_GEV
    if np.any(t < 0) or mass_GeV <= 0:
        raise ValueError('Physical recoil and mass required')
    return (t+np.sqrt(t*t+2*mass_GeV*t))/2


def vector_kinematic_factor(recoil_keV, energy_GeV, mass_GeV):
    """Spin-zero/vector-charge kernel with exact elastic endpoint.

    1-T/E-mT/(2E^2)=(1-Emin/E)(1+(Emin-T)/E).
    The factorized form prevents cancellation at threshold. Zero below the
    kinematic threshold is a support restriction, not clipping a negative rate.
    Odd-A spin/axial corrections are outside this charge-only approximation.
    """
    t, e = np.broadcast_arrays(np.asarray(recoil_keV)*KEV_GEV, np.asarray(energy_GeV))
    if np.any(t < 0) or np.any(e <= 0) or not np.isfinite(t+e).all():
        raise ValueError('Invalid scattering kinematics')
    lo = minimum_energy(t/KEV_GEV, mass_GeV)
    out = np.zeros_like(e, dtype=float)
    use = e >= lo
    out[use] = (1-lo[use]/e[use])*(1+(lo[use]-t[use])/e[use])
    return out


def flux_integral(flux, recoil_keV, mass_GeV, order=8, max_energy=None):
    """Positive Gauss quadrature on each log-linear flux-table interval."""
    r = np.asarray(recoil_keV, float)
    if r.ndim != 1 or np.any(r <= 0) or not np.isfinite(r).all() or order < 4:
        raise ValueError('Positive recoil vector and quadrature order required')
    hi_limit = flux.energy_GeV[-1] if max_energy is None else float(max_energy)
    if not flux.energy_GeV[0] < hi_limit <= flux.energy_GeV[-1]:
        raise ValueError('Flux integration domain')
    nodes, weights = np.polynomial.legendre.leggauss(order)
    emin = minimum_energy(r, mass_GeV)
    out = np.zeros_like(r)
    for a, b in zip(flux.energy_GeV[:-1], flux.energy_GeV[1:]):
        b = min(b, hi_limit)
        lower = np.maximum(a, emin)
        use = lower < b
        if not np.any(use):
            continue
        l, h = np.log(lower[use]), np.log(b)
        e = np.exp((l[:, None]+h)/2+(h-l[:, None])*nodes/2)
        integrand = flux.value(e)*vector_kinematic_factor(r[use, None], e, mass_GeV)*e
        out[use] += np.sum(integrand*weights, axis=1)*(h-l)/2
    if np.any(out < 0) or not np.isfinite(out).all():
        raise ArithmeticError('Nonphysical neutrino integral')
    return out


def recoil_rate(flux, recoil_keV, order=8, max_energy=None):
    """events / kg / day / keV; natural Xe, vector weak charge + Helm only.

    d sigma/dT = GF^2 m Qw^2/(4pi) * kinematic * F_Helm^2.
    Nuclei/kg, cm2/GeV^-2, keV/GeV and seconds/day each enter once.
    No normalization to the anomalous event or official yield occurs here.
    """
    r = np.asarray(recoil_keV, float)
    out = np.zeros_like(r)
    for iso in nuclei('Xe'):
        m, a, z = iso['nuclear_mass_GeV'], iso['A'], iso['Z']
        q = np.sqrt(2*m*r*KEV_GEV)
        qw = a-z-(1-4*SIN2W)*z
        out += (iso['nuclei_per_kg']*DAY_SECONDS*GEV2_CM2*KEV_GEV*GF**2*m*qw**2/(4*np.pi)
                *helm_squared(q, a)*flux_integral(flux, r, m, order, max_energy))
    if np.any(out < 0) or not np.isfinite(out).all():
        raise ArithmeticError('Invalid neutrino recoil spectrum')
    return out


def integrated_weights(flux, knots, order=8):
    """Integrate rate times piecewise-linear response hats, not rate at knots."""
    knots = np.asarray(knots)
    z, w = np.polynomial.legendre.leggauss(order)
    lo, hi = knots[:-1], knots[1:]
    e = ((lo[:, None]+hi[:, None])/2+(hi-lo)[:, None]*z/2)
    weights = recoil_rate(flux, e.ravel()).reshape(e.shape)*(hi-lo)[:, None]*w/2
    f = (e-lo[:, None])/(hi-lo)[:, None]
    result = np.zeros(len(knots))
    result[:-1] += np.sum(weights*(1-f), axis=1)
    result[1:] += np.sum(weights*f, axis=1)
    return result
