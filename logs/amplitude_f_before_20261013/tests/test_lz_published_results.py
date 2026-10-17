"""Reference identity and fail-closed handling of incomplete published grids."""
from pathlib import Path
import pytest
from dm_discovery.lz_experiment import DEFAULT_ARCHIVE
from dm_discovery.lz_published_results import load_published_results, lookup_result

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def catalog():
    return load_published_results(ROOT/DEFAULT_ARCHIVE)


def test_published_fixed_coordinate(catalog):
    assert len(catalog['tables']) == 43
    row = lookup_result(catalog, 'O01s', 1000, 350)
    assert row['row']['source_row_1based'] == 19
    assert row['row']['values']['Upper Limit'] == .14
    assert row['row']['values']['Lower Limit'] == .04
    assert row['row']['values']['Local Significance'] == 3.3
    assert row['nll'] is None and row['constraint_decision'] is None
    assert not catalog['likelihood_available']


@pytest.mark.parametrize('mass,delta', [(400,350), (1000,100), (549.6,343.5)])
def test_missing_cells_are_not_interpolated(catalog, mass, delta):
    result = lookup_result(catalog, 'O01s', mass, delta)
    assert result['status'] == 'not_tabulated' and result['row'] is None
    assert result['global_pvalue'] is None


def test_axis_conventions_and_copy(catalog):
    result = lookup_result(catalog, 'L01s', 40)
    assert result['row']['values']['Upper Limit'] == 9.8e-6
    result['row']['values']['Upper Limit'] = -1
    assert lookup_result(catalog, 'L01s', 40)['row']['values']['Upper Limit'] == 9.8e-6
    for table, mass, delta in [('O01s',1000,None), ('L01s',40,0), ('O01s',float('nan'),0), ('O01s',True,0)]:
        with pytest.raises(ValueError):
            lookup_result(catalog, table, mass, delta)


def test_new_release_requires_review(tmp_path):
    import tarfile
    import io
    target = tmp_path/'different.tar.gz'
    with tarfile.open(target, 'w:gz') as handle:
        info = tarfile.TarInfo('new.yaml'); raw = b'name: new release\n'; info.size = len(raw)
        handle.addfile(info, io.BytesIO(raw))
    with pytest.raises(ValueError, match='Unreviewed'):
        load_published_results(target)
