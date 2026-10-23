"""Independent integration/units and likelihood-derivative tests; not tail calibration."""
from pathlib import Path
import numpy as np
import pytest
from scipy.integrate import quad
from dm_discovery.atmospheric_neutrino import (
    Flux, load_dune, minimum_energy, vector_kinematic_factor, flux_integral,
    recoil_rate, integrated_weights)
from dm_discovery.atmospheric_likelihood import AtmosphericLikelihood
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.lz_ec_background import _drop_aux
from test_lz_ec_measured import fixture

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/atmospheric_neutrino_20261015'


def test_exact_endpoint_and_supported_domain():
    lo = minimum_energy(248., 122.)
    assert lo == pytest.approx(.12311999739828934)
    assert vector_kinematic_factor(248., lo, 122.) == 0
    assert vector_kinematic_factor(248., lo*.99, 122.) == 0
    assert vector_kinematic_factor(248., lo*1.01, 122.) > 0
    with pytest.raises(ValueError):
        vector_kinematic_factor(248., -1., 122.)


def test_flux_solid_angle_and_energy_units():
    p = DATA/'dune_with_muon_solmin.d'
    f = load_dune(p)
    raw = np.loadtxt(p, skiprows=2)
    assert f.per_cm2_s_GeV[0] == pytest.approx(sum(raw[0, 1:])*4*np.pi/1e4)
    assert f.value(.01) == pytest.approx(f.per_cm2_s_GeV[0])
    with pytest.raises(ValueError):
        f.value(.009)
    with pytest.raises(ValueError):
        Flux(np.array([1., 2., 3.]), np.array([1., 0., 1.]), 'invalid')


@pytest.mark.parametrize('er', [1., 5., 50., 120., 248., 700.])
def test_independent_scalar_quad_vs_production(er):
    f = load_dune(DATA/'dune_with_muon_solmin.d')
    m = 122.
    t = er*1e-6
    emin = (t+np.sqrt(t*t+2*m*t))/2
    # Explicit scalar formula and adaptive quadrature, independent of the
    # production positive/factorized kernel and Gauss interval integration.
    lo = max(emin, f.energy_GeV[0])
    points = np.r_[lo, f.energy_GeV[(f.energy_GeV > lo)]]
    ref = 0.
    for a, b in zip(points[:-1], points[1:]):
        ref += quad(lambda z: float(f.value(np.exp(z)))*np.exp(z)*
                    (1-t/np.exp(z)-m*t/(2*np.exp(2*z))), np.log(a), np.log(b),
                    epsabs=1e-12, epsrel=1e-10)[0]
    assert flux_integral(f, np.array([er]), m)[0] == pytest.approx(ref, rel=1e-8)


def test_flux_scaling_and_response_hat_integral():
    f = load_dune(DATA/'dune_with_muon_solmin.d')
    g = Flux(f.energy_GeV, 3*f.per_cm2_s_GeV, 'triple')
    e = np.linspace(10., 300., 10)
    assert np.allclose(recoil_rate(g, e), 3*recoil_rate(f, e), rtol=1e-12)
    w = integrated_weights(f, e, order=16)
    ref = quad(lambda x: recoil_rate(f, np.array([x]))[0], e[0], e[-1],
               epsabs=1e-15, epsrel=1e-6)[0]
    assert w.sum() == pytest.approx(ref, rel=1e-5)
    assert np.all(w >= 0)


@pytest.mark.parametrize('free', [False, True])
def test_atmospheric_replacement_joint_gradients(free):
    old = fixture()
    d = old.spec.model_dump(mode='json')
    d['parameters'].append(dict(name='atmospheric_NR', lower=0., upper=30., initial=1., role='background'))
    d['components'].append(dict(name='atmospheric_NR', normalization='atmospheric_NR',
        expected_counts={s:[.03,.07] for s in ['science','prompt','delayed']}, source='synthetic'))
    # Use the existing independent synthetic tensor; no real observations.
    tensors = [old.bank['lines']['I125'][0]['tensor']]
    if free:
        tensors += [old.bank['lines']['I125'][1]['tensor']]
    e = AtmosphericLikelihood(ExperimentSpec.model_validate(d), old.bank, old.inputs,
        old.config, 'test_signal', atmospheric_tensors=tensors,
        raw_science_yields=[.12]*len(tensors), free_bands=free)
    x = e.initial.copy()
    x[e.index['gain1_z']] = .23
    f, grad, mu, aux = e._compute(x)
    for j, name in enumerate(e.names):
        h = 1e-5
        xp, xm = x.copy(), x.copy()
        xp[j] += h; xm[j] -= h
        numeric = (e._compute(xp)[0]-e._compute(xm)[0])/(2*h)
        assert grad[j] == pytest.approx(numeric, rel=2e-4, abs=2e-4), name
    _, _, components = e.prediction(x)
    assert 'atmospheric_NR' not in components
    assert np.allclose(sum(components.values()), mu)
    for k in range(len(tensors)):
        assert components[f'atmospheric_band_{k}'][:2].sum() == pytest.approx(.12)
    if free:
        assert grad[e.index['atmospheric_NR']] == pytest.approx(0., abs=1e-12)
