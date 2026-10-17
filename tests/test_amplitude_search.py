from pathlib import Path
import numpy as np
import pytest
from dm_discovery.amplitude_search import AngularExperiment, choose_support, DIRAC_CERTIFICATE_SHA256
from dm_discovery.certified_contacts import CertifiedContacts
from dm_discovery.matching import exact_bilinear_amplitude


@pytest.fixture(scope='module')
def experiment():
    root = Path(__file__).resolve().parents[1]
    basis = CertifiedContacts(root/'data/theory_certificates_v2/dirac_d8.json', DIRAC_CERTIFICATE_SHA256).basis()
    return AngularExperiment(basis)


def test_signal_uses_coherent_amplitude_not_sum_of_channel_rates(experiment):
    vv = next(i for i,t in enumerate(experiment.basis) if t.left == t.right == 'V' and t.operator_dimension == 6)
    got = experiment.signal([0, vv], [.7, -.6])
    reference = []
    for k,w in zip(experiment.points, experiment.weights):
        a = (.7*exact_bilinear_amplitude('SS', 3, 2, k.momentum, np.arccos(k.cos_theta))
             -.6*exact_bilinear_amplitude('VV', 3, 2, k.momentum, np.arccos(k.cos_theta)))/100
        reference.append(w*np.sum(abs(a)**2)/4)
    np.testing.assert_allclose(got, reference, rtol=3e-13)
    incoherent = experiment.signal([0], [.7])+experiment.signal([vv], [-.6])
    assert np.linalg.norm(got-incoherent)/np.linalg.norm(incoherent) > .3


def test_feedback_changes_next_support(experiment):
    history = [dict(status='evaluated', nll=0., support=[0], coefficients=[0.])]
    supports = []
    for injected in (3, 6, 9, 15, 25, 35):
        observed = experiment.background+experiment.single_shapes[:, injected]
        proposal, reason = choose_support(experiment, observed, history, {(0,)})
        supports.append(tuple(proposal))
        assert reason['memory_entries'] == 1
    assert len(set(supports)) >= 3
    assert choose_support(experiment, observed, [], set())[0] == [0]


def test_invalid_support_is_rejected(experiment):
    with pytest.raises(ValueError):
        experiment.signal([0, 0], [1., 2.])
    with pytest.raises(ValueError):
        experiment.signal([36], [1.])
