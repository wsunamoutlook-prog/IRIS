import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import control461 as control


@pytest.mark.parametrize('common_root', [False, True])
def test_junit_records_external_module_identity(tmp_path, common_root):
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'pytest.ini').write_text('[pytest]\n')
    modules = {}
    for campaign, module in [('previous', 'test_phase'), ('extension', 'test_extension')]:
        folder = tmp_path / campaign / 'maintenance'
        folder.mkdir(parents=True)
        path = folder / (module + '.py')
        path.write_text('def test_identical_name():\n    assert True\n')
        modules[module] = path
    results = tmp_path / 'tests.xml'
    subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', '--rootdir', str(tmp_path if common_root else project),
         '--junitxml', str(results), *map(str, modules.values())],
        check=True, cwd=project, capture_output=True, timeout=60,
        env=dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', PYTEST_ADDOPTS=''),
    )
    if common_root:
        names = sorted((module, 'test_identical_name') for module in modules)
        expected = hashlib.sha256(json.dumps(names,separators=(',',':')).encode()).hexdigest()
        proof = control.regression_result(results)
        assert (proof['tests'], proof['failed'], proof['skipped'], proof['case_list_sha256']) == (2,0,0,expected)
    else:
        with pytest.raises(ValueError, match='Incomplete continuation regression suite'):
            control.regression_result(results)


def test_cluster_verification_sets_root_shared_by_the_project_and_campaigns():
    script = Path(__file__).with_name('stage.sbatch').read_text()
    assert 'top='+str(control.TOP) in script
    assert '--rootdir="$top"' in script
    assert '"$stage/test_receipts.py"' in script
