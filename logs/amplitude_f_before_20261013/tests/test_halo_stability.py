"""Numerical-domain regressions, independent normalization and halo limits."""
import numpy as np
import pytest
from scipy.integrate import quad

from dm_discovery.physics import C_KMS, eta, halo_norm, speed_pdf
from dm_discovery.schemas import Halo


def radial_normalization(h):
    # Independently integrate the original Galactic 3D density. Scaling to
    # [0, 1] retains relative accuracy even when normalization is O(z^3).
    z = h.vesc_kms / h.v0_kms
    return 4*z**3/np.sqrt(np.pi)*quad(
        lambda u: u*u*np.exp(-(z*u)**2), 0, 1,
        epsabs=0, epsrel=2e-13,
    )[0]


def angular_pdf(v, h):
    # Direct angular integral in the lab frame; no erf/expm1/exprel formula.
    a, b, escape = h.v0_kms/C_KMS, h.vlab_kms/C_KMS, h.vesc_kms/C_KMS
    upper = min(1., (escape*escape-v*v-b*b)/(2*v*b))
    if upper <= -1:
        return 0.
    norm = radial_normalization(h)
    return quad(lambda u: 2*np.pi*v*v*np.exp(-(v*v+b*b+2*v*b*u)/(a*a))
                /(norm*np.pi**1.5*a**3), -1, upper,
                epsabs=0, epsrel=2e-11)[0]


@pytest.mark.parametrize("h", [
    Halo(),
    Halo(vlab_kms=1e-15),
    Halo(v0_kms=544/1e-4),
    Halo(v0_kms=544/20),
    Halo(v0_kms=544/20, vlab_kms=544e-15),
    Halo(vlab_kms=543.9),
    Halo(vlab_kms=2.19999),
    Halo(vlab_kms=2.20001),
])
def test_halo_domain_has_normalized_density_and_independent_angular_reference(h):
    assert halo_norm(h) == pytest.approx(radial_normalization(h), rel=2e-13)
    maximum = (h.vesc_kms+h.vlab_kms)/C_KMS
    break_point = (h.vesc_kms-h.vlab_kms)/C_KMS
    points = [break_point] if min(break_point, maximum-break_point) > 1e-9*maximum else None
    integral = quad(lambda v: float(speed_pdf(v, h)), 0, maximum,
                    points=points, epsabs=1e-11, epsrel=1e-11)[0]
    assert integral == pytest.approx(1., abs=2e-10)
    for fraction in (.1, .5, .99):
        speed = maximum*fraction
        assert speed_pdf(speed, h) == pytest.approx(angular_pdf(speed, h), rel=2e-10, abs=1e-300)


def test_tiny_lab_speed_does_not_become_zero_signal():
    h = Halo(vlab_kms=1e-15)
    z = h.vesc_kms/h.v0_kms
    speeds = np.array([0., 110., 300., 543.])
    x = speeds/h.v0_kms
    expected = 2*(np.exp(-x*x)-np.exp(-z*z)) / (
        np.sqrt(np.pi)*(h.v0_kms/C_KMS)*radial_normalization(h))
    np.testing.assert_allclose(eta(speeds/C_KMS, h), expected, rtol=2e-13)
    assert eta(110/C_KMS, h) == pytest.approx(1202.0923544395189, rel=2e-14)
    # The escape boundary is a partial angular shell for every positive vlab,
    # even when z +/- y would round to z. Its PDF tends to half the inner limit.
    boundary = 2*z*z*np.exp(-z*z)/(np.sqrt(np.pi)*(h.v0_kms/C_KMS)*radial_normalization(h))
    assert speed_pdf(h.vesc_kms/C_KMS, h) == pytest.approx(boundary, rel=2e-13)
    assert eta(h.vesc_kms/C_KMS, h) > 0


@pytest.mark.parametrize("h", [Halo(), Halo(vlab_kms=1e-15),
                                    Halo(v0_kms=544/1e-4), Halo(v0_kms=544/20),
                                    Halo(v0_kms=544/20, vlab_kms=544e-15)])
def test_inverse_speed_agrees_with_integrated_pdf_including_tails(h):
    maximum = (h.vesc_kms+h.vlab_kms)/C_KMS
    break_point = (h.vesc_kms-h.vlab_kms)/C_KMS
    for fraction in (0., .2, .8, .999, 1-1e-8):
        lower = fraction*maximum
        # Almost coincident breakpoints can destabilize QUADPACK itself.
        margin = max(1e-9*(maximum-lower), 64*np.finfo(float).eps*maximum)
        points = [break_point] if lower+margin < break_point < maximum-margin else None
        reference = quad(lambda v: float(speed_pdf(v, h))/v, lower, maximum,
                         points=points, epsabs=0, epsrel=2e-9, limit=200)[0]
        assert eta(lower, h) == pytest.approx(reference, rel=2e-7, abs=1e-300)
    assert eta(1.001*maximum, h) == 0


def test_default_halo_reference_is_preserved():
    assert eta(110/C_KMS, Halo()) == pytest.approx(997.7004584408305, rel=1e-14)


@pytest.mark.parametrize("kwargs", [
    {"v0_kms": 1e12}, {"v0_kms": 1.}, {"vlab_kms": 1e-200},
    {"v0_kms": 1e-300, "vesc_kms": 2e-300, "vlab_kms": 1e-300},
])
def test_unvalidated_extreme_ratios_fail_explicitly(kwargs):
    with pytest.raises(ValueError, match="SHM numerical domain"):
        Halo(**kwargs)


@pytest.mark.parametrize("value", [np.nan, np.inf, -1.])
def test_invalid_minimum_speed_is_not_silently_clipped(value):
    with pytest.raises(ValueError, match="Finite nonnegative"):
        eta(value)
