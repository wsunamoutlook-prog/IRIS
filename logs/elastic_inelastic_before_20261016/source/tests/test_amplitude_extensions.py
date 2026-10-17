from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

from dm_discovery.amplitude_space import (
    ElasticPoint, ContactSpec, ContactTerm, contact_matrix, regular_term,
    GAMMA, G5, CLIFFORD, METRIC, _external, current, project_f,
)
from dm_discovery.amplitude_extensions import (
    TransitionPoint, VectorPole, ScalarBubbleExchange, majorana_contact_matrix, CHARGE_PARITY,
)
from dm_discovery.certified_contacts import CertifiedContacts
from dm_discovery.partial_waves import project, reconstruct, helicity_matrix, tree_elastic_check, wigner_d

ROOT = Path(__file__).resolve().parents[1]
CERTIFICATES = {
    'dirac': 'd4e0aa318ce12de76b94cef872c01752a1d75e8f7a79ab4cb201c57a8f501ca2',
    'majorana': 'eda49147a40c62efb7621ee6f587377662a1b71cca5728c5c589d42a5f6efee3',
}


def cert(nature):
    return CertifiedContacts(ROOT/f'data/theory_certificates_v2/{nature}_d8.json', CERTIFICATES[nature])


def term(name, **kw):
    pairs = ((0, 1),) if name in ('VV', 'VA', 'AV', 'AA') else ((0, 2), (1, 3)) if name == 'TT' else ()
    return ContactTerm(left=name[0], right=name[1], pairs=pairs, **kw)


@pytest.mark.parametrize('ma,mb,w', [(3, 4, 8), (4, 3, 8), (3, 4, 6), (4, 3, 6), (3, 3, 8)])
def test_transition_conservation_and_independent_trace(ma, mb, w):
    k = TransitionPoint(m_chi=ma, m_chi_out=mb, m_target=2, sqrt_s=w, cos_theta=.3)
    p = k.vectors()
    np.testing.assert_allclose(p[0]+p[1], p[2]+p[3], atol=2e-14)
    np.testing.assert_allclose(np.sum(p*p*METRIC, axis=1), np.array([ma, 2, mb, 2])**2, atol=2e-14)
    assert np.sum((p[0]-p[2])**2*METRIC) == pytest.approx(k.t, abs=1e-14)
    a = regular_term(term('SS'), k)
    # Trace identity with unequal masses, independent of the explicit spinor sum.
    assert np.sum(abs(a)**2)/4 == pytest.approx(((ma+mb)**2-k.t)*(16-k.t), rel=2e-14)
    reverse = SimpleNamespace(m_chi=mb, m_chi_out=ma, m_target=2, vectors=lambda: p[[2, 3, 0, 1]])
    for name in ('SS', 'SP', 'PS', 'PP', 'VV', 'VA', 'AV', 'AA', 'TT'):
        np.testing.assert_allclose(regular_term(term(name), reverse), regular_term(term(name), k).conj().T, atol=4e-14)
    if k.momentum*k.momentum_out > 0:
        assert project_f(regular_term(term('AA'), k), k)['relative_error'] < 1e-12


def test_closed_transition_is_not_a_numerical_zero():
    with pytest.raises(ValueError, match='closed'):
        TransitionPoint(m_chi=3, m_chi_out=4, m_target=2, sqrt_s=5.9, cos_theta=.3)


@pytest.mark.parametrize('ma,mb', [(3, 3), (3, 4), (4, 3)])
def test_vector_pole_ward_identity_longitudinal_and_scaling(ma, mb):
    k = TransitionPoint(m_chi=ma, m_chi_out=mb, m_target=2, sqrt_s=8, cos_theta=.3)
    co, ci, no, ni = _external(k)
    q = k.vectors()[0]-k.vectors()[2]
    contract = lambda tensor: np.einsum('m,mij->ij', METRIC*q, tensor)
    np.testing.assert_allclose(contract(current(co, GAMMA, ci)), (ma-mb)*current(co, np.eye(4), ci), atol=2e-14)
    np.testing.assert_allclose(contract(current(co, GAMMA@G5, ci)), -(ma+mb)*current(co, G5, ci), atol=2e-14)
    np.testing.assert_allclose(contract(current(no, GAMMA@G5, ni)), 4*current(no, G5, ni), atol=2e-14)
    pole = VectorPole(mass_GeV=10, chi_axial=.2, target_axial=.3)
    # q.J_chi q.J_N = 2*mN*(ma+mb) P_chi P_N with P=i gamma5.
    reference = .06*(regular_term(term('AA'), k)-4*(ma+mb)/100*regular_term(term('PP'), k))/(100-k.t)
    np.testing.assert_allclose(pole.matrix(k), reference, atol=2e-16)
    scaled = TransitionPoint(m_chi=ma*1000, m_chi_out=mb*1000, m_target=2000, sqrt_s=8000, cos_theta=.3)
    np.testing.assert_allclose(pole.model_copy(update={'mass_GeV': 10000}).matrix(scaled), pole.matrix(k), rtol=2e-14, atol=1e-16)


def test_charge_conjugation_and_majorana_derivatives():
    c = 1j*GAMMA[2]@GAMMA[0]
    for name, matrices in CLIFFORD.items():
        for g in matrices.reshape(-1, 4, 4):
            np.testing.assert_allclose(c@g.T@np.linalg.inv(c), CHARGE_PARITY[name]*g, atol=1e-15)
    k = ElasticPoint(m_chi=3, m_target=2, momentum=2, cos_theta=.3)
    for name in ('SS', 'SP', 'PS', 'PP', 'AV', 'AA', 'VV', 'VA', 'TT'):
        spec = ContactSpec(reference_GeV=7, terms=(term(name),))
        np.testing.assert_allclose(majorana_contact_matrix(spec, k), contact_matrix(spec, k) if CHARGE_PARITY[name[0]] == 1 else 0, atol=1e-15)
    # V contracted with own momentum k is 2m*S, and survives the exchange projection.
    own_k = ContactTerm(left='V', right='S', momenta=('k',), pairs=((0, 1),))
    np.testing.assert_allclose(majorana_contact_matrix(ContactSpec(reference_GeV=7, terms=(own_k,)), k),
                               6*regular_term(term('SS'), k)/7**3, atol=1e-15)
    spec = ContactSpec(reference_GeV=7, terms=(term('VV', s_power=1),))
    u = 2*(9+4)-k.s-k.t
    np.testing.assert_allclose(majorana_contact_matrix(spec, k), (k.s-u)/2/7**4*regular_term(term('VV'), k), atol=1e-15)


@pytest.mark.parametrize('nature,dimensions', [('dirac', [10, 18, 36]), ('majorana', [6, 8, 18])])
@pytest.mark.parametrize('m,n,p,z', [(3, 2, 2, .2), (1, 1, .7, -.6), (50, .939, .01, .9)])
def test_all_714_certificate_relations_at_new_mass_points(nature, dimensions, m, n, p, z):
    certificate = cert(nature)
    assert [len(certificate.basis(d)) for d in (6, 7, 8)] == dimensions
    evaluator = contact_matrix if nature == 'dirac' else majorana_contact_matrix
    k = ElasticPoint(m_chi=m, m_target=n, momentum=p, cos_theta=z)
    for raw in certificate.generators:
        original = ContactSpec(reference_GeV=7, terms=(raw,))
        reduced = certificate.reduce(original, m, n)
        a, b = evaluator(original, k), evaluator(reduced, k)
        # Absolute floor is necessary for on-shell zero identities; no clipping of M.
        np.testing.assert_allclose(a, b, rtol=3e-10, atol=3e-10)


def test_certificate_identity_is_checked():
    with pytest.raises(ValueError, match='hash'):
        CertifiedContacts(ROOT/'data/theory_certificates_v2/dirac_d8.json', '0'*64)


@pytest.mark.parametrize('z', [-20., -1e-12, 0., 1., 15., 16., 25., 100.])
def test_constructive_loop_cut_and_real_subtractions(z):
    loop = ScalarBubbleExchange(mediator_GeV=20, intermediate_GeV=2, kappa_GeV=1, g_chi=.2, g_target=.3)
    cut = loop.cut_check(z)
    assert cut['twice_imaginary_self_energy'] == pytest.approx(cut['phase_space_cut'], abs=2e-12)
    if z <= 16:
        assert np.imag(loop.self_energy(z)) == pytest.approx(0, abs=1e-15)
    if 0 < abs(z) < 1e-6:
        # B0(z)-z/(6m^2) begins at z^2/(60m^4).
        assert loop.self_energy(z)/z**2 == pytest.approx(1/(32*np.pi**2*60*2**4), rel=1e-12)
    scaled = loop.model_copy(update={'mediator_GeV': 20000, 'intermediate_GeV': 2000, 'kappa_GeV': 1000})
    assert scaled.self_energy(z*1e6) == pytest.approx(loop.self_energy(z)*1e6, abs=1e-11, rel=1e-11)


def test_loop_rejects_breakdown_and_preserves_tree_limit():
    loop = ScalarBubbleExchange(mediator_GeV=20, intermediate_GeV=2, kappa_GeV=0, g_chi=.2, g_target=.3)
    assert loop.coefficients(-3)['one_loop'] == 0
    with pytest.raises(ValueError, match='pole'):
        loop.coefficients(400)
    with pytest.raises(ValueError, match='perturbative'):
        loop.model_copy(update={'kappa_GeV': 1e5}).coefficients(-3)


def test_wigner_normalization_and_partial_wave_independent_scalar_limit():
    assert wigner_d(1, 0, 0, .7) == pytest.approx(np.cos(.7))
    x, w = np.polynomial.legendre.leggauss(40)
    for j in range(4):
        for l in range(4):
            integral = sum(a*wigner_d(j, 0, 0, np.arccos(z))*wigner_d(l, 0, 0, np.arccos(z)) for z, a in zip(x, w))
            assert integral == pytest.approx(2/(2*j+1) if j == l else 0, abs=1e-13)
    # A pure J=0 helicity amplitude has a_00=beta*C/(16pi), independently of a contact model.
    def amplitude(k):
        theta = np.arccos(k.cos_theta)
        from dm_discovery.partial_waves import _rotation
        initial = np.kron(np.eye(2), _rotation(np.pi))
        final = np.kron(_rotation(theta), _rotation(theta)@_rotation(np.pi))
        h = np.zeros((4, 4)); h[0, 0] = 3
        return final@h@initial.T
    a = project(amplitude, 3, 2, 2, j_max=3, quadrature=24)
    k = ElasticPoint(m_chi=3, m_target=2, momentum=2, cos_theta=.2)
    assert a[0, 0, 0] == pytest.approx(2*2/np.sqrt(k.s)*3/(16*np.pi), rel=1e-14)
    np.testing.assert_allclose(a[1:], 0, atol=1e-15)


@pytest.mark.parametrize('name', ['SS', 'AA', 'VA', 'SP', 'TT'])
def test_partial_wave_check_reconstruction_and_failing_bound(name):
    f = lambda k: regular_term(term(name), k)/100
    good = tree_elastic_check(f, 3, 2, [.05, 2.], j_max=4, quadrature=16)
    assert good['status'] == 'within_tested_tree_bound'
    assert not good['full_s_matrix_certificate']
    bad = tree_elastic_check(lambda k: f(k)*1e6, 3, 2, [2.], j_max=4, quadrature=16)
    assert bad['points'][0]['status'] == 'violates_tested_tree_bound'


def test_unresolved_angular_pole_is_not_a_pass():
    from dm_discovery.amplitude_space import ScalarPole
    pole = ScalarPole(mass_GeV=.01, chi_scalar=.01, target_scalar=.01)
    report = tree_elastic_check(pole.matrix, 3, 2, [2.], j_max=2, quadrature=16)
    assert report['points'][0]['status'] == 'numerical_unresolved'


@pytest.mark.parametrize('m,n,p,c', [(3, 2, 2, .2), (1, 1, .7, -.6), (10, .939, 1., .4)])
def test_analytic_chart_inverse_all_directions(m, n, p, c):
    from dm_discovery.analytic_chart import analytic_f
    from dm_discovery.amplitude_space import chart
    k = ElasticPoint(m_chi=m, m_target=n, momentum=p, cos_theta=c)
    # Every unit coordinate is reconstructed, so every linear combination is covered.
    for column in chart(k).T:
        got = analytic_f(column.reshape(4, 4), k)
        numeric = project_f(column.reshape(4, 4), k)
        np.testing.assert_allclose(got['F'], numeric['F'], rtol=3e-11, atol=3e-11)
    for t in cert('dirac').basis():
        matrix = regular_term(t, k)
        result = analytic_f(matrix, k)
        assert result['relative_error'] < 3e-11


@pytest.mark.parametrize('p,c', [(0, .3), (1e-10, .3), (2, 1), (2, -1)])
def test_analytic_chart_singular_limits_keep_regular_physics(p, c):
    from dm_discovery.analytic_chart import analytic_f
    k = ElasticPoint(m_chi=3, m_target=2, momentum=p, cos_theta=c)
    matrix = regular_term(term('AA'), k)
    assert np.isfinite(matrix).all()
    assert analytic_f(matrix, k)['F'] is None


def test_photon_ward_identity_physical_pole_and_anapole_cancellation():
    from dm_discovery.amplitude_extensions import PointFermionPhotonExchange
    for q in (np.array([1., .2, -.3, .4]), np.array([0., 1., 2., 3.])):
        model = PointFermionPhotonExchange(magnetic_GeV_inv=.1, electric_GeV_inv=-.2, anapole_GeV_inv2=.3)
        np.testing.assert_allclose(np.einsum('m,mij->ij', METRIC*q, model.vertex(q)), 0, atol=3e-15)
    for z in (.2, 1.):
        k = ElasticPoint(m_chi=3, m_target=2, momentum=2, cos_theta=z)
        anapole = PointFermionPhotonExchange(anapole_GeV_inv2=.3)
        np.testing.assert_allclose(anapole.matrix(k), -.3*regular_term(term('AV'), k), atol=3e-14)
    with pytest.raises(ValueError, match='Physical massless'):
        PointFermionPhotonExchange(magnetic_GeV_inv=.1).matrix(k)
    np.testing.assert_array_equal(PointFermionPhotonExchange(magnetic_GeV_inv=.1,
                                  target_charge_coupling=0).matrix(k), np.zeros((4, 4)))
    k = k.model_copy(update={'cos_theta': .2})
    model = PointFermionPhotonExchange(magnetic_GeV_inv=.1, electric_GeV_inv=-.2, anapole_GeV_inv2=.3)
    co, ci, no, ni = _external(k)
    jc = current(co, model.vertex(k.vectors()[0]-k.vectors()[2]), ci)
    jn = current(no, GAMMA, ni)
    direct = sum(g*np.kron(c,n) for g,c,n in zip(METRIC,jc,jn))/(-k.t)
    np.testing.assert_allclose(model.matrix(k), direct, rtol=1e-13, atol=1e-13)
    scaled = ElasticPoint(m_chi=3000, m_target=2000, momentum=2000, cos_theta=.2)
    model_scaled = PointFermionPhotonExchange(magnetic_GeV_inv=.1/1000, electric_GeV_inv=-.2/1000,
                                             anapole_GeV_inv2=.3/1e6)
    np.testing.assert_allclose(model_scaled.matrix(scaled), model.matrix(k), rtol=1e-13, atol=1e-13)
