import pytest
from dm_discovery.backend_audit import validate_probe_request


def test_probe_cannot_promote_to_experiment():
    with pytest.raises(ValueError):
        validate_probe_request(dict(mode='official_reproduction',energies_keV=[10],timeout_seconds=90))


@pytest.mark.parametrize('energies',[[248],[float('nan')],[0],[],[10]*33,['10']])
def test_probe_rejects_unsupported_grid(energies):
    with pytest.raises(ValueError):
        validate_probe_request(dict(mode='archived_backend_audit_only',energies_keV=energies,timeout_seconds=90))


def test_probe_config_is_bounded():
    validate_probe_request(dict(mode='archived_backend_audit_only',energies_keV=[.1,38],timeout_seconds=90))
    with pytest.raises(ValueError):
        validate_probe_request(dict(mode='archived_backend_audit_only',energies_keV=[1],timeout_seconds=0))
