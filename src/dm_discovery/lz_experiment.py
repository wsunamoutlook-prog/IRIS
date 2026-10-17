"""Pinned LZ three-sample observations and an honest count-only baseline.

No 2-D background PDF is manufactured from the fitted science events. The
baseline integrates away S1/S2 and cannot explain or assign significance to the
248 keV candidate. Its parameter is SELECTED science signal yield, not a coupling.
"""
from pathlib import Path
import hashlib
import json
import tarfile
import yaml
import numpy as np

from .experiment_likelihood import ExperimentSpec, ExperimentLikelihood, ObservedBins
from .schemas import digest, Strict
from .joint_likelihood import _number
from .storage import write_json
from .signal_contract import histogram_observations, edges
from pydantic import Field, field_validator, model_validator
from typing import Literal

LZ_RELEASE_SHA = 'c1191aea9ee7935ca1e7a13368227dea8710f5b3bb0433007f88f886073bc91c'
DEFAULT_ARCHIVE = 'data/lz_release_network_20260922T212400Z/HEPData_182472_v1_yaml.tar.gz'
RELEASE_DOI = '10.17182/hepdata.182472.v1'
SAMPLES = {'science': ('Science.yaml', 1710), 'prompt': ('PromptVeto.yaml', 66),
           'delayed': ('DelayedVeto.yaml', 55)}


def load_observations(archive):
    from .release_inspection import inspect_release
    archive = Path(archive)
    # Bounds, no links, path traversal or archive execution; original bytes stay intact.
    inventory = inspect_release(archive)
    if inventory['archive_sha256'] != LZ_RELEASE_SHA:
        raise ValueError('Unreviewed release version/hash; do not silently accept a new payload')
    observations = {}
    with tarfile.open(archive) as t:
        for name, (file, count) in SAMPLES.items():
            d = yaml.safe_load(t.extractfile('HEPData-ins3199115-v1-yaml/'+file).read())
            x = d['independent_variables']; y = d['dependent_variables']
            if len(x) != 1 or len(y) != 1 or x[0]['header']['name'] != 'S1c [phd]' or y[0]['header']['name'] != 'log(S2c [phd])':
                raise ValueError('Changed event coordinate schema')
            xv = x[0]['values']; yv = y[0]['values']
            if len(xv) != count or len(yv) != count: raise ValueError('Changed event count')
            pairs = [[float(a['value']), float(b['value'])] for a, b in zip(xv, yv)]
            if not np.all(np.isfinite(pairs)): raise ValueError('Nonfinite event coordinates')
            observations[name] = dict(event_sample_id=RELEASE_DOI+'/'+name,
                selection_id='LZ-2026-WS-unsalted-'+name,
                coordinates='S1c_phd_log10S2c_phd', events=pairs)
    return dict(archive_sha256=LZ_RELEASE_SHA, doi=RELEASE_DOI, samples=observations,
                observations_kind='real', coordinate_note='log10 from submission description',
                dataset_hash=digest(observations))


def observed_bins(data, *, x_edges=None, y_edges=None):
    out = []
    if (x_edges is None) != (y_edges is None): raise ValueError('Both observed axes required')
    for name, sample in data['samples'].items():
        if x_edges is None:
            h = dict(counts=[len(sample['events'])], binning_id='full-selected-sample-total-v1')
        else:
            h = histogram_observations(sample['events'], x_edges, y_edges)
        out.append(ObservedBins(name=name, event_sample_id=sample['event_sample_id'],
                                selection_id=sample['selection_id'], **h))
    return tuple(out)


def count_baseline(data, background_input, *, signal_upper=2000.):
    """One Gaussian per background, not three reuses of the same auxiliary."""
    b = background_input
    params = [dict(name='signal_strength', lower=0, upper=signal_upper, initial=1, role='signal')]
    components = []; aux_names = []; sigmas = []
    for row in b['components']:
        name = row['name']; param = 'beta_'+name
        params.append(dict(name=param, lower=0, upper=10, initial=1, role='background'))
        components.append(dict(name=name, normalization=param,
            expected_counts={k: [row['prefit_selected_counts'][k]] for k in SAMPLES},
            source=b['source']+';prefit_tables_1_S1_S2'))
        aux_names.append(param)
        sigmas.append(row['science_sigma']/row['prefit_selected_counts']['science'])
    # Published accidental tagging probabilities. Explicit exclusive approximation;
    # science yield is the signal parameter, so ratios divide by science survival.
    pp, pd = b['unrelated_prompt_probability'], b['unrelated_delayed_probability']
    ps = 1-pp-pd
    if ps <= 0: raise ValueError('Invalid accidental tagging partition')
    components.append(dict(name='signal', normalization='signal_strength',
        expected_counts=dict(science=[1.], prompt=[pp/ps], delayed=[pd/ps]), source=b['source']+';unrelated_veto_probabilities'))
    pn, dn = b['neutron_prompt_probability'], b['neutron_delayed_probability']
    params += [dict(name='neutron_total', lower=0, upper=1000, initial=1, role='background'),
               dict(name='lambda_PN', lower=0, upper=1, initial=pn, role='tagging'),
               dict(name='lambda_DN', lower=0, upper=1, initial=dn, role='tagging')]
    components.append(dict(name='detector_neutrons', normalization='neutron_total',
        expected_counts={k: [1.] for k in SAMPLES}, source=b['source']+';exclusive_neutron_partition_assumption',
        fractions=dict(science=dict(offset=1, coefficients=dict(lambda_PN=-1, lambda_DN=-1)),
                       prompt=dict(offset=0, coefficients=dict(lambda_PN=1)),
                       delayed=dict(offset=0, coefficients=dict(lambda_DN=1)))))
    aux_names += ['lambda_PN', 'lambda_DN']; sigmas += [b['neutron_prompt_sigma'], b['neutron_delayed_sigma']]
    observations = [1.]*(len(aux_names)-2)+[pn, dn]
    return ExperimentSpec.model_validate(dict(analysis_id='LZ2026-three-sample-count-baseline',
        inference_tier='approximate_recast', observations_kind='real', representation='sample_totals',
        data_source_hash=data['archive_sha256'], samples=observed_bins(data), parameters=params, components=components,
        auxiliary=dict(names=aux_names, observation=observations, covariance=np.diag(np.square(sigmas)).tolist(),
                       independence='independent_of_event_samples'),
        sample_independence='conditionally_independent_disjoint_event_samples',
        count_convention='bin_integrated_counts_exposure_and_selection_applied_once',
        assumptions=tuple(b['assumptions'])))


class LZLikelihoodConfig(Strict):
    archive: str = DEFAULT_ARCHIVE
    mode: Literal['count_baseline', 'binned_templates'] = 'count_baseline'
    background_input: str = 'configs/lz_count_prefit_inputs.json'
    template_model: str | None = None
    s1_edges: tuple[float, ...] | None = None
    log10_s2_edges: tuple[float, ...] | None = None
    signal_strength_grid: tuple[float, ...] = Field(default=(0., 1., 10., 100., 300.), min_length=1, max_length=30)
    max_evaluations_per_fit: int = Field(default=1600, ge=3, le=10000)
    max_iterations: int = Field(default=500, ge=1, le=5000)
    signal_upper: float = Field(default=2000, gt=0)

    @field_validator('signal_strength_grid', mode='before')
    @classmethod
    def grid(cls, v):
        a = tuple(_number(x, 'Signal strength') for x in v)
        if any(x < 0 for x in a): raise ValueError('Negative signal strength')
        return a

    @field_validator('s1_edges', 'log10_s2_edges', mode='before')
    @classmethod
    def valid_edges(cls, v): return None if v is None else edges(v)

    @model_validator(mode='after')
    def compatible(self):
        if not np.isfinite(self.signal_upper) or max(self.signal_strength_grid) > self.signal_upper:
            raise ValueError('Strength grid exceeds finite declared bound')
        if self.mode == 'binned_templates' and (self.s1_edges is None or self.log10_s2_edges is None):
            raise ValueError('Explicit 2-D binning required')
        if self.mode == 'count_baseline' and any(v is not None for v in [self.template_model, self.s1_edges, self.log10_s2_edges]):
            raise ValueError('Do not mix count-only and 2-D likelihood configurations')
        return self


def run_lz_likelihood(root, config, output):
    from .search import source_fingerprint, snapshot_sources
    root = Path(root); output = Path(output)
    validation = json.loads((root/'logs/validation_summary.json').read_text())
    source_hash = source_fingerprint(root)
    if validation.get('status') != 'passed' or validation.get('source_hash') != source_hash:
        raise ValueError('Run validate first; current source validation required')
    output.mkdir(parents=True, exist_ok=False)
    write_json(output/'config.json', config.model_dump(mode='json'), True)
    snapshot_sources(root, output)
    try:
        data = load_observations(root/config.archive)
        write_json(output/'observations.json', data, True)
        meta = dict(evaluator_version='experiment-poisson-shared-transfer-1.0.0', source_hash=source_hash,
                    release_hash=LZ_RELEASE_SHA, dataset_hash=data['dataset_hash'],
                    inference_tier='approximate_recast', global_pvalue=None, full_LZ_likelihood=False,
                    physics_calls=0, llm_calls=0, toys=0)
        if config.mode == 'count_baseline':
            raw = (root/config.background_input).read_bytes()
            bg = json.loads(raw)
            write_json(output/'prefit_inputs.json', bg, True)
            meta['prefit_input_hash'] = hashlib.sha256(raw).hexdigest()
            spec = count_baseline(data, bg, signal_upper=config.signal_upper)
        else:
            if not config.template_model or not (root/config.template_model).is_file():
                result = dict(**meta, status='missing_data', nll=None,
                    reason='Real events acquired; 2-D signal/background templates and auxiliary model still required',
                    missing=['normalized signal response', 'background expected-count templates', 'auxiliary/transfer model'])
                write_json(output/'summary.json', result, True); return result
            spec = ExperimentSpec.model_validate_json((root/config.template_model).read_text())
            expected = observed_bins(data, x_edges=config.s1_edges, y_edges=config.log10_s2_edges)
            if spec.observations_kind != 'real' or spec.data_source_hash != LZ_RELEASE_SHA or spec.representation != 'binned_s1_log10_s2':
                raise ValueError('Template likelihood must identify this real release and 2-D representation')
            if tuple(s.model_dump() for s in spec.samples) != tuple(s.model_dump() for s in expected):
                raise ValueError('Template observations/selection/binning differ from actual released events')
        engine = ExperimentLikelihood(spec)
        meta['observations_hash'] = data['dataset_hash']
        meta['dataset_hash'] = engine.dataset_hash
        write_json(output/'likelihood_spec.json', spec.model_dump(mode='json'), True)
        options = dict(max_evaluations=config.max_evaluations_per_fit, max_iterations=config.max_iterations)
        fits = []
        for i, strength in enumerate(config.signal_strength_grid):
            fit = engine.profile({'signal_strength': strength}, **options)
            write_json(output/f'profile_{i:03d}.json', fit, True); fits.append(fit)
        best = engine.profile(**options)
        write_json(output/'best_fit.json', best, True)
        finite = [f['evaluation']['nll'] for f in fits if f.get('evaluation') and f['evaluation']['nll'] is not None]
        base_nll = best['evaluation']['nll'] if best.get('evaluation') else None
        minimum_consistent = base_nll is not None and (not finite or base_nll <= min(finite)+1e-7)
        ready = best['converged'] and all(f['converged'] for f in fits) and minimum_consistent
        summary = dict(**meta, status='completed' if ready else 'review_required',
            representation=spec.representation, likelihood_hash=engine.likelihood_hash,
            observed_counts={s.name: sum(s.counts) for s in spec.samples},
            best_fit=best, profile_grid=[dict(signal_strength=float(a), status=f['status'],
                nll=f['evaluation']['nll'] if f.get('evaluation') else None,
                delta_nll=(f['evaluation']['nll']-base_nll) if ready and f.get('evaluation') and f['evaluation']['nll'] is not None else None)
                for a, f in zip(config.signal_strength_grid, fits)],
            optimizer_evaluations=sum(f['optimizer_evaluations'] for f in fits+[best]),
            minimum_consistent=minimum_consistent, fits=len(fits)+1,
            confidence_intervals=None, local_pvalue=None, assumptions=spec.assumptions,
            scientific_scope='selected-yield count-only diagnostic; no candidate shape information' if config.mode=='count_baseline'
                             else 'explicit caller-supplied 2-D template approximation')
        write_json(output/'summary.json', summary, True); return summary
    except Exception as exc:
        write_json(output/'failure.json', dict(status='failed', error_type=type(exc).__name__, message=str(exc),
                                             global_pvalue=None), True)
        raise
