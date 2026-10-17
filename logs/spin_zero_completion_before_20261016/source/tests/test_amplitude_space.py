"""Independent existing spinors, trace formulas, regular limits and input gates."""
from types import SimpleNamespace
import numpy as np
import pytest
from dm_discovery.amplitude_space import (
    ElasticPoint, ContactTerm, ContactSpec, ScalarPole, contact_generators,
    contact_matrix, regular_term, chart, project_f, aa_f, subtracted_bubble, SIGMA,
)
from dm_discovery.matching import exact_bilinear_amplitude


def point(p=2., c=.2):
    return ElasticPoint(m_chi=3., m_target=2., momentum=p, cos_theta=c)


def term(name):
    pairs = ((0, 1),) if name in ("VV", "AA", "VA", "AV") else ((0, 2), (1, 3)) if name == "TT" else ()
    return ContactTerm(left=name[0], right=name[1], pairs=pairs)


@pytest.mark.parametrize("name", ["SS", "SP", "PS", "PP", "VV", "AA"])
@pytest.mark.parametrize("p,c", [(2., .2), (.001, .999999), (0., 1.)])
def test_independent_legacy_spinor_reference(name, p, c):
    actual = regular_term(term(name), point(p, c))
    expected = exact_bilinear_amplitude(name, 3., 2., p, np.arccos(c))
    np.testing.assert_allclose(actual, expected, rtol=2e-10, atol=1e-13)


@pytest.mark.parametrize("p,c", [(2., -.7), (.01, .9), (0., 1.)])
def test_ss_analytic_trace(p, c):
    k = point(p, c)
    got = np.sum(abs(regular_term(term("SS"), k))**2)/4
    assert got == pytest.approx((4*k.m_chi**2-k.t)*(4*k.m_target**2-k.t), rel=1e-13)


def test_all_generated_contractions_have_f_at_generic_point():
    # Coverage of this finite enumerator, NOT proof of completeness of all contact EFTs.
    k = point()
    for t in contact_generators():
        a = regular_term(t, k)
        if np.linalg.norm(a) < 1e-12:
            continue  # redundant/zero contractions are intentionally retained in raw enumeration
        got = project_f(a, k)
        assert got["status"] == "ok"
        assert got["relative_error"] < 2e-11


@pytest.mark.parametrize("name", ["VA", "AV", "TT"])
def test_non_four_seed_coordinates(name):
    k = point()
    a = regular_term(term(name), k)
    result = project_f(a, k)
    assert np.count_nonzero(abs(result["F"]) > 1e-9) > 3
    np.testing.assert_allclose(chart(k)@result["F"], a.ravel(), rtol=1e-12, atol=1e-12)


@pytest.mark.parametrize("p,c", [(2., .2), (1., -.8), (3., .9)])
def test_six_correlated_aa_coefficients(p, c):
    k = point(p, c)
    a = regular_term(term("AA"), k)
    f = aa_f(k, 1.)
    assert np.count_nonzero(f) == 6
    np.testing.assert_allclose(chart(k)@f, a.ravel(), rtol=1e-11, atol=1e-10)
    np.testing.assert_allclose(project_f(a, k)["F"], f, rtol=1e-10, atol=1e-10)


@pytest.mark.parametrize("p,c", [(0., .2), (1e-10, .2), (2., 1.), (2., -1.)])
def test_bad_chart_is_not_bad_physics(p, c):
    k = point(p, c)
    a = regular_term(term("AA"), k)
    assert np.isfinite(a).all()
    assert project_f(a, k)["F"] is None
    if p <= 1e-10:
        limit = -4*k.m_chi*k.m_target*sum(np.kron(s, s) for s in SIGMA)
        np.testing.assert_allclose(a, limit, atol=1e-12)


def test_dimension_zero_under_unit_rescaling_and_hermiticity():
    k = point()
    terms = (term("TT"), ContactTerm(left="S", right="A", momenta=("q",), pairs=((0, 1),)),
             ContactTerm(left="V", right="A", pairs=((0, 1),), t_power=1))
    a = contact_matrix(ContactSpec(reference_GeV=7, terms=terms), k)
    scale = 1000.
    rescaled = ElasticPoint(m_chi=3*scale, m_target=2*scale, momentum=2*scale, cos_theta=.2)
    b = contact_matrix(ContactSpec(reference_GeV=7*scale, terms=terms), rescaled)
    np.testing.assert_allclose(a, b, rtol=1e-13, atol=1e-13)
    reverse = SimpleNamespace(m_chi=k.m_chi, m_target=k.m_target,
                              vectors=lambda: k.vectors()[[2, 3, 0, 1]])
    for t in terms:
        np.testing.assert_allclose(regular_term(t, reverse), regular_term(t, k).conj().T, atol=1e-12)


def test_tensor_duality_and_dimension_bounds():
    # Two epsilon tensors are reducible to metrics; one epsilon suffices as raw grammar.
    assert any(t.epsilon and t.left == "T" and t.right == "T" for t in contact_generators())
    assert set(t.operator_dimension for t in contact_generators()) == {6, 7, 8}
    with pytest.raises(ValueError):
        ContactTerm(left="V", right="V")
    with pytest.raises(ValueError):
        ContactTerm(left="S", right="S", s_power=1, t_power=1)
    with pytest.raises(ValueError):
        ContactTerm(left="S", right="S", h=float("nan"))


def test_scalar_pole_factorization_and_mass_dimension():
    pole = ScalarPole(mass_GeV=10, chi_scalar=.2, chi_pseudo=-.3, target_scalar=.4, target_pseudo=.1)
    k = point()
    residue = pole.f(k)[[0, 1, 4, 5]].reshape(2, 2)*(100-k.t)
    assert np.linalg.det(residue) == pytest.approx(0, abs=1e-16)
    expected = sum(g*h*regular_term(term(a+b), k)/(100-k.t)
                   for a, g in (("S", .2), ("P", -.3))
                   for b, h in (("S", .4), ("P", .1)))
    np.testing.assert_allclose(pole.matrix(k), expected, atol=1e-14)


def test_bubble_cut_and_spacelike_analytic_value():
    # Independent closed form; not the Feynman-parameter quadrature implementation.
    m, z = 2., -3.
    r = np.sqrt(1-4*m*m/z)
    assert subtracted_bubble(z, m) == pytest.approx(2-r*np.log((r+1)/(r-1)), abs=2e-12)
    assert subtracted_bubble(0, m) == 0
    assert subtracted_bubble(-1e-18, m).real == pytest.approx(-1e-18/(6*m*m), rel=1e-13, abs=0)
    z = 25.
    beta = np.sqrt(1-4*m*m/z)
    expected = 2-beta*np.log((1+beta)/(1-beta)) + 1j*np.pi*beta
    assert subtracted_bubble(z, m) == pytest.approx(expected, abs=2e-10)
    # 2 Im B0 is the declared two-particle discontinuity divided by i.
    assert 2*subtracted_bubble(z, m).imag == pytest.approx(2*np.pi*beta)
