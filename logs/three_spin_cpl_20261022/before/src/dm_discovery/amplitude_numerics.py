"""Numerical resolution is distinct from a physical pole or exclusion.

The propagator tests are homogeneous in mass units. No absolute GeV cutoff,
invented width or amplitude clipping is used. General coherent sums fail closed
when their roundoff budget cannot resolve the total. Registered identities can
instead be evaluated in a stable representation (see derivative_born).
"""
import math
import numpy as np


class PhysicalPole(ValueError):
    """A pole at the declared invariant; a resonance prescription is required."""


class NumericalAmplitudeError(ArithmeticError):
    """The amplitude is unresolved; this is never a physical rejection."""


def checked_denominator(terms, *, declared_pole=False):
    terms = [float(x) for x in terms]
    if not np.isfinite(terms).all():
        raise NumericalAmplitudeError('Nonfinite propagator inputs')
    value = math.fsum(terms)
    if declared_pole:
        raise PhysicalPole('At physical pole at declared invariant; no width supplied')
    scale = math.fsum(abs(x) for x in terms)
    if value == 0 or abs(value) <= 32*np.finfo(float).eps*scale:
        raise NumericalAmplitudeError('Propagator denominator numerically unresolved; not a certified physical pole')
    return value


def t_denominator(mass, t):
    square=mass*mass
    if not np.isfinite(square) or (square==0 and mass!=0):
        raise NumericalAmplitudeError('Squared mediator mass outside floating-point range; not a physical pole')
    return checked_denominator((square, -t), declared_pole=t == square)


def fermion_denominator(point, mass, channel):
    """M²-r² using on-shell masses, without subtracting two nucleon masses.

    s: (M-mN)(M+mN)-mi²-2 p_i.pN.
    u: (M-mN)(M+mN)-mf²+2 p_f.pN.
    The mass-difference factor is exactly zero for identical registered masses.
    """
    p = point.vectors()
    if channel not in ('s', 'u'):
        raise ValueError('Expected s or u channel')
    incoming = channel == 's'
    v = p[0] if incoming else p[2]
    m = point.m_chi if incoming else getattr(point, 'm_chi_out', point.m_chi)
    sign = -2. if incoming else 2.
    terms = [(mass-point.m_target)*(mass+point.m_target), -m*m,
             sign*v[0]*p[1, 0]]
    terms.extend(-sign*v[i]*p[1, i] for i in range(1, 4))
    pole = incoming and hasattr(point, 'sqrt_s') and point.sqrt_s == mass
    return checked_denominator(terms, declared_pole=pole)


def coherent_sum(matrices, shape, *, relative_budget=1e-10):
    """Compensated entry sums plus a conservative inter-block roundoff gate.

    This gate does not certify cancellation *inside* an individual matrix.
    A symmetry zero must be eliminated algebraically before this routine;
    unrelated floating-point blocks summing to zero are not a certified zero.
    """
    pieces = [np.asarray(m, complex) for m in matrices]
    if not pieces:
        return np.zeros(shape, complex)
    if any(m.shape != shape or not np.isfinite(m).all() for m in pieces):
        raise NumericalAmplitudeError('Invalid coherent amplitude block')
    scale = sum(float(np.max(np.abs(m))) for m in pieces)
    if scale == 0:
        return np.zeros(shape, complex)
    out = np.empty(shape, complex)
    for idx in np.ndindex(shape):
        out[idx] = complex(math.fsum(m[idx].real for m in pieces),
                           math.fsum(m[idx].imag for m in pieces))
    error = 16*np.finfo(float).eps*scale
    total = float(np.max(np.abs(out)))
    if len(pieces)>1 and error > relative_budget*total:
        raise NumericalAmplitudeError('Coherent cancellation unresolved at declared precision; use a correlated stable construction')
    return out
