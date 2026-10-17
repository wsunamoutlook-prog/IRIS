from pathlib import Path
import numpy as np
import pytest
from dm_discovery.cross_scale import (VectorBenchmark, PhotonYields, DwarfSED, UnsupportedInput,
                                     photon_flux, cms_readiness, QUARK_MASSES, GEV2_TO_CM2, C_CM_S)
from dm_discovery.amplitude_space import ElasticPoint, chart
from dm_discovery.matching import exact_bilinear_amplitude

DATA = Path(__file__).resolve().parents[1]/"data/cross_scale_v1_20261009"


@pytest.fixture(scope="module")
def inputs():
    return PhotonYields(DATA), DwarfSED(DATA)


@pytest.mark.parametrize("mass,mediator", [(200., 600.), (1000., 3000.), (3000., 8000.)])
def test_annihilation_against_independent_lorentz_trace(mass, mediator):
    card = VectorBenchmark(m_chi_GeV=mass, mediator_GeV=mediator, g_chi=.2, g_quark=.05)
    metric = np.diag([1., -1., -1., -1.])
    p = np.array([mass, 0, 0, 0])
    # Tr[(p2/-m)gamma^mu(p1/+m)gamma^nu]/4 at threshold.
    initial = 2*np.outer(p, p) - metric*2*mass**2
    for q, mf in QUARK_MASSES.items():
        momentum = np.sqrt(mass**2-mf**2)
        f = np.array([mass, momentum, 0, 0]); fb = np.array([mass, -momentum, 0, 0])
        final = 4*(np.outer(f, fb)+np.outer(fb, f)-metric*(f@metric@fb+mf**2))
        contraction = np.sum(initial*(metric@final@metric))
        m2 = 3*card.g_chi**2*card.g_quark**2*contraction/(
            (mediator**2-4*mass**2)**2+(mediator*card.width())**2)
        expected = momentum/mass/(32*np.pi*mass**2)*m2*GEV2_TO_CM2*C_CM_S
        assert card.sigma_v_by_flavour()[q] == pytest.approx(expected, rel=1e-13)


def test_shared_low_energy_coupling_and_resonance_gate():
    card = VectorBenchmark(m_chi_GeV=1000, mediator_GeV=3000, g_chi=.2, g_quark=.05)
    assert card.nucleon_c1() == pytest.approx(dict(proton=3*.01/3000**2, neutron=3*.01/3000**2))
    with pytest.raises(ValueError, match="resonance"):
        VectorBenchmark(m_chi_GeV=1000, mediator_GeV=2000, g_chi=.2, g_quark=.05)


def test_shared_card_actual_f_and_quark_scattering():
    card = VectorBenchmark(m_chi_GeV=1000, mediator_GeV=3000, g_chi=.2, g_quark=.05)
    k = ElasticPoint(m_chi=1000, m_target=4.18, momentum=500, cos_theta=.2)
    f = card.quark_f(k)
    expected = (.2*.05/(3000**2-k.t)*
                exact_bilinear_amplitude("VV", 1000, 4.18, 500, np.arccos(.2)))
    np.testing.assert_allclose((chart(k)@f["F"]).reshape(4, 4), expected, rtol=1e-12, atol=1e-16)
    # At rest VV reduces to 4m_chi*m_q times identity, before nucleon vector charges.
    rest = ElasticPoint(m_chi=1000, m_target=4.18, momentum=0, cos_theta=1)
    np.testing.assert_allclose(card.quark_matrix(rest), 4*1000*4.18*.2*.05/3000**2*np.eye(4), atol=1e-16)


def test_pppc_grid_nodes_and_no_extrapolation(inputs):
    yields, sed = inputs
    mass, i = 1000., 100
    row = np.flatnonzero(yields.masses == mass)[0]
    energy = mass*10**yields.logx[i]
    expected = yields.values["b"][row, i]/(np.log(10)*energy)
    assert yields.dnde(mass, np.array([energy]), "b")[0] == pytest.approx(expected, rel=1e-13)
    assert yields.dnde(mass, np.array([mass*2]), "b")[0] == 0
    with pytest.raises(UnsupportedInput):
        yields.dnde(1, sed.energy_GeV, "b")
    with pytest.raises(UnsupportedInput):
        yields.dnde(mass, np.array([1e-12]), "b")


def test_released_sed_knots_and_outside_rejection(inputs):
    _, sed = inputs
    # Independent sum of stored knots (floating multiplication may shift by roundoff).
    for j in (0, 3, 10):
        got = sed.log_likelihood(sed.norm[:, j]*sed.ref_dnde)
        assert got == pytest.approx(sed.loglike[:, j].sum(), abs=1e-12)
    with pytest.raises(UnsupportedInput, match="outside"):
        sed.log_likelihood(sed.norm[:, -1]*sed.ref_dnde*1.01)
    with pytest.raises(UnsupportedInput):
        sed.log_likelihood(-np.ones(26))


def test_null_profile_and_dirac_flux_normalization(inputs):
    yields, sed = inputs
    null = sed.profile_j(np.zeros(26))
    assert null["delta_nll_vs_null"] == pytest.approx(0, abs=1e-12)
    assert null["log10J"] == pytest.approx(sed.log10j, abs=1e-8)
    card = VectorBenchmark(m_chi_GeV=1000, mediator_GeV=3000, g_chi=.2, g_quark=.05)
    flux = photon_flux(card, yields, sed)
    # Derive normalization from n_chi n_antichi = rho_total^2/(4m^2), then 1/(4pi).
    spectral = sum(rate*yields.dnde(1000, sed.energy_GeV, "q" if q in ("u", "d", "s") else q)
                   for q, rate in card.sigma_v_by_flavour().items())
    np.testing.assert_allclose(flux, spectral*10**sed.log10j/(4*1000**2)/(4*np.pi)/1000, rtol=1e-14)
    got = sed.profile_j(flux)
    assert not got["boundary_optimum"]
    # Independent dense one-dimensional profile for this one fixed card.
    grid = np.linspace(-.6, .6, 10001)
    nll = [-sed.log_likelihood(flux*10**d)+.5*(d/.12)**2 for d in grid]
    expected = min(nll)+sed.log_likelihood(np.zeros(26))
    assert got["delta_nll_vs_null"] == pytest.approx(expected, abs=3e-7)


def test_cms_data_available_but_not_a_score():
    result = cms_readiness(DATA)
    assert result["bins"] == 66
    assert result["covariance_min_eigenvalue"] > 8
    assert result["likelihood"] is None
    assert result["status"] == "blocked_for_scoring"


def test_joint_dwarfs_share_particle_card_and_profile_once(inputs):
    from dm_discovery.cross_scale import DwarfJointSED
    joint = DwarfJointSED(DATA, ['Draco', 'Sculptor'], accept_conditional_independence=True)
    card = VectorBenchmark(m_chi_GeV=1000, mediator_GeV=3000, g_chi=.2, g_quark=.05)
    got = joint.evaluate(card, inputs[0])
    separate = [s.profile_j(photon_flux(card, inputs[0], s)) for s in joint.seds]
    assert got['delta_nll_vs_null'] == pytest.approx(sum(x['delta_nll_vs_null'] for x in separate), abs=1e-12)
    assert got['global_pvalue'] is None
    assert got['separations'][0]['degrees'] == pytest.approx(131.0495983115809, abs=1e-10)
    assert got['inference_tier'] == 'approximate_recast'


def test_joint_dwarfs_reject_overlap_and_silent_independence():
    from dm_discovery.cross_scale import DwarfJointSED
    with pytest.raises(UnsupportedInput, match='explicit'):
        DwarfJointSED(DATA, ['Draco', 'Sculptor'])
    with pytest.raises(UnsupportedInput, match='distinct'):
        DwarfJointSED(DATA, ['Draco', 'Draco'], accept_conditional_independence=True)
    with pytest.raises(UnsupportedInput, match='overlap'):
        DwarfJointSED(DATA, ['Draco', 'Ursa_Minor'], accept_conditional_independence=True)
