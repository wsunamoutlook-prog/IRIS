from pathlib import Path
import numpy as np
import pytest

from dm_discovery.amplitude_observables import DensityAmplitude, recoil_rate, xenon_prediction, xenon_score
from dm_discovery.amplitude_space import ElasticPoint, chart
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.cross_scale import VectorBenchmark
from dm_discovery.external_o1 import rate_by_element, nuclei
from dm_discovery.schemas import Halo
from dm_discovery.xenon_likelihood import Xenon1TLikelihood

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('delta', [0, 200, 350])
@pytest.mark.parametrize('target', ['Xe', 'CaWO4', 'CF3I', 'C3F8'])
def test_constant_F_recovers_preexisting_target_rate(delta, target):
    c = DensityAmplitude(form='polynomial', delta_keV=delta)
    e = np.array([.5, 5, 30, 80, 150, 248, 350, 700.])
    reference = sum(rate_by_element(e, target, 1000, delta, 1e-8, Halo()).values())
    np.testing.assert_allclose(recoil_rate(c, e, target), reference, rtol=3e-15, atol=1e-100)


@pytest.mark.parametrize('form,extra', [
    ('polynomial', {'polynomial': (1, -2)}),
    ('scalar_pole', {'mediator_GeV': .3}),
    ('scalar_loop', {'mediator_GeV': .3, 'intermediate_GeV': .2, 'kappa_GeV': .1}),
])
def test_full_spin_trace_F_chart_and_mass_dimensions(form, extra):
    c = DensityAmplitude(form=form, mass_GeV=500, delta_keV=150, **extra)
    k = TransitionPoint(m_chi=500, m_chi_out=500.00015, m_target=.939,
                        sqrt_s=500.939+.02, cos_theta=.21)
    m = c.matrix(k)
    reference = c.f(k.t)**2*((k.m_chi+k.m_chi_out)**2-k.t)*(4*k.m_target**2-k.t)
    assert np.sum(abs(m)**2)/4 == pytest.approx(reference, rel=3e-14)
    np.testing.assert_allclose((chart(k)@c.f_vector(k)['F']).reshape(4, 4), m, rtol=3e-14, atol=1e-20)
    values = c.model_dump()
    values.update(mass_GeV=1000, delta_keV=300, coefficient_GeV_minus2=c.coefficient_GeV_minus2/4)
    if form == 'polynomial': values['q_reference_GeV'] *= 2
    else: values['mediator_GeV'] *= 2
    if form == 'scalar_loop':
        values['intermediate_GeV'] *= 2; values['kappa_GeV'] *= 2
    scaled = DensityAmplitude.model_validate(values)
    doubled = TransitionPoint(m_chi=1000, m_chi_out=1000.0003, m_target=1.878,
                              sqrt_s=2*k.sqrt_s, cos_theta=k.cos_theta)
    np.testing.assert_allclose(scaled.matrix(doubled), m, rtol=4e-14, atol=1e-20)


def test_contact_node_changes_sign_before_squaring_and_isotope_t_is_not_averaged():
    c = DensityAmplitude(form='polynomial', polynomial=(1, -2))
    assert c.f(-.01) > 0 and c.f(-.04) < 0
    assert c.f(-.03125) == pytest.approx(0, abs=1e-25)
    # Zero for one Xe isotope is not a zero of the natural-isotope response.
    ma = next(x['nuclear_mass_GeV'] for x in nuclei('Xe') if x['A'] == 131)
    e = .03125/(2*ma*1e-6)
    assert recoil_rate(c, np.array([e]))[0] > 0
    c0 = c.model_copy(update={'polynomial': (1., 0.)})
    naive_average = recoil_rate(c0, np.array([e]))[0]*(1-2*(2*ma*e*1e-6)/.25**2)**2
    assert naive_average == 0


def test_unsupported_spin_and_hidden_parameters_do_not_become_density_O1():
    with pytest.raises(ValueError): DensityAmplitude(form='AA')
    with pytest.raises(ValueError): DensityAmplitude(form='polynomial', polynomial=(1, 2, 3))
    with pytest.raises(ValueError): DensityAmplitude(form='polynomial', mediator_GeV=1)
    with pytest.raises(ValueError): DensityAmplitude(form='scalar_loop', mediator_GeV=1)
    with pytest.raises(ValueError): DensityAmplitude(form='scalar_pole', mediator_GeV=0)
    with pytest.raises(ValueError): DensityAmplitude(form='polynomial', polynomial=(np.nan, 0))


def test_elastic_shared_quark_card_and_no_independent_nucleon_override():
    q = VectorBenchmark(m_chi_GeV=1000, mediator_GeV=3000, g_chi=.2, g_quark=.05)
    c = DensityAmplitude(form='vector_quark', elementary=q)
    assert c.f(0) == pytest.approx(q.nucleon_c1()['proton'])
    k = ElasticPoint(m_chi=1000, m_target=.939, momentum=100, cos_theta=.2)
    result = c.f_vector(k)
    np.testing.assert_allclose((chart(k)@result['F']).reshape(4, 4), c.matrix(k), atol=1e-18, rtol=1e-10)
    # At halo-scale momenta the generic coordinates fail, not the amplitude.
    slow = k.model_copy(update={'momentum': .1})
    assert c.f_vector(slow)['status'] == 'coordinate_ill_conditioned'
    assert np.isfinite(c.matrix(slow)).all()
    with pytest.raises(ValueError): DensityAmplitude(form='vector_quark', elementary=q, delta_keV=1)
    with pytest.raises(ValueError): DensityAmplitude(form='vector_quark', elementary=q, neutron_ratio=2)
    with pytest.raises(ValueError): DensityAmplitude(form='vector_quark', elementary=q, coefficient_GeV_minus2=1e-7)


def test_loop_cut_is_constructive_and_perturbative_domain_is_enforced():
    c = DensityAmplitude(form='scalar_loop', mediator_GeV=.3, intermediate_GeV=.2, kappa_GeV=.1)
    row = c.loop().cut_check(.25)
    assert row['twice_imaginary_self_energy'] == pytest.approx(row['phase_space_cut'], rel=1e-13)
    bad = c.model_copy(update={'kappa_GeV': 100.})
    with pytest.raises(ValueError, match='perturbative'): bad.f(-.1)


def test_real_xenon_outside_support_is_never_a_pass_or_zero_likelihood():
    x = Xenon1TLikelihood(ROOT)
    c = DensityAmplitude(form='polynomial', delta_keV=350)
    a, b = xenon_prediction(c, x, 24), xenon_prediction(c, x, 48)
    np.testing.assert_allclose(a['selected_bins'], b['selected_bins'], atol=1e-20)
    assert a['outside_true_count'] == pytest.approx(b['outside_true_count'], rel=1e-7)
    assert a['selected_bins'].sum() == 0 and a['outside_true_count'] > 0
    score = xenon_score(a, x, 1e12)
    assert score['nll'] == 0 and score['full_response_nll'] is None
    assert score['status'] == 'missing_high_or_low_energy_response'
    assert score['all_constraints_satisfied'] is None
    # The literal null has no omitted counts; a valid null is distinct from an unknown response.
    assert xenon_score(a, x, 0)['status'] == 'bounded_response'
