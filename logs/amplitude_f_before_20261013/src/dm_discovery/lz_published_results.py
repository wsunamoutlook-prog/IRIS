"""Exact lookup of published LZ results, never a reconstructed likelihood.

Coupling values retain the release's native convention. No conversion to our
theory couplings, interpolation, significance transfer, or constraint is implied.
"""
from pathlib import Path
import copy
import hashlib
import math
import tarfile
import yaml

from .lz_experiment import LZ_RELEASE_SHA, RELEASE_DOI
from .release_inspection import inspect_release

RESULTS_VERSION = 'lz-published-results-v1.0.0'
FIELDS = ('Upper Limit', 'Lower Limit', 'Median', '+1 sigma', '-1 sigma',
          '+2 sigma', '-2 sigma', 'Local Significance')


def load_published_results(archive):
    archive = Path(archive)
    inventory = inspect_release(archive)
    if inventory['archive_sha256'] != LZ_RELEASE_SHA:
        raise ValueError('Unreviewed release version/hash')
    tables = {}
    prefix = 'HEPData-ins3199115-v1-yaml/'
    with tarfile.open(archive) as handle:
        docs = list(yaml.safe_load_all(handle.extractfile(prefix+'submission.yaml').read()))
        for meta in docs:
            if 'data_file' not in meta or meta['data_file'] in ('Science.yaml', 'PromptVeto.yaml', 'DelayedVeto.yaml'):
                continue
            raw = handle.extractfile(prefix+meta['data_file']).read()
            data = yaml.safe_load(raw)
            columns = data['independent_variables']+data['dependent_variables']
            names = [c['header']['name'] for c in columns]
            inelastic = meta['name'].startswith('O')
            expected = ['Mass (GeV)']+(['Delta (keV)'] if inelastic else [])+list(FIELDS)
            if names != expected or len({len(c['values']) for c in columns}) != 1:
                raise ValueError('Changed result table schema')
            rows = []; seen = set()
            for index, values in enumerate(zip(*(c['values'] for c in columns)), start=1):
                row = {n: float(v['value']) for n, v in zip(names, values)}
                if not all(math.isfinite(v) for v in row.values()):
                    raise ValueError('Nonfinite result')
                key = (row['Mass (GeV)'], row.get('Delta (keV)'))
                if key in seen:
                    raise ValueError('Duplicate model coordinate')
                seen.add(key)
                if not (0 <= row['Lower Limit'] <= row['Upper Limit'] and
                        0 <= row['-2 sigma'] <= row['-1 sigma'] <= row['Median'] <= row['+1 sigma'] <= row['+2 sigma']):
                    raise ValueError('Inconsistent interval ordering')
                rows.append(dict(source_row_1based=index, values=row))
            tables[meta['name']] = dict(table_doi=meta['table_doi'], description=meta['description'],
                file=meta['data_file'], sha256=hashlib.sha256(raw).hexdigest(),
                headers=[c['header'] for c in columns], has_delta_axis=inelastic, rows=rows)
    if len(tables) != 43:
        raise ValueError('Unexpected result table count')
    return dict(status='published_reference_only', evaluator_version=RESULTS_VERSION,
        dataset_hash=LZ_RELEASE_SHA, inference_tier=None, doi=RELEASE_DOI,
        tables=tables, likelihood_available=False, global_pvalue=None,
        warning='Published results are correlated with these LZ events; never multiply them as independent likelihood terms. Native coupling convention is not converted.')


def lookup_result(catalog, table, mass_GeV, delta_keV=None):
    """Exact published coordinate only; absent grid cells stay missing."""
    for value in (mass_GeV, delta_keV):
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)):
            raise ValueError('Finite numeric coordinates required')
    if mass_GeV is None or mass_GeV <= 0:
        raise ValueError('Positive mass required')
    if table not in catalog['tables']:
        raise ValueError('Unknown published table')
    data = catalog['tables'][table]
    if data['has_delta_axis'] != (delta_keV is not None):
        raise ValueError('Delta axis must match the selected table')
    matches = [r for r in data['rows'] if r['values']['Mass (GeV)'] == mass_GeV
               and r['values'].get('Delta (keV)') == delta_keV]
    return dict(status='published_reference_only' if matches else 'not_tabulated',
        table=table, table_doi=data['table_doi'], mass_GeV=mass_GeV, delta_keV=delta_keV,
        row=copy.deepcopy(matches[0]) if matches else None, interpolation=False,
        nll=None, constraint_decision=None, global_pvalue=None,
        evaluator_version=RESULTS_VERSION, dataset_hash=catalog['dataset_hash'], inference_tier=None)
