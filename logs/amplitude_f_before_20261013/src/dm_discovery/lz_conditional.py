"""Published rate information for explicitly conditional LZ response analyses."""
import numpy as np

from .experiment_likelihood import ExperimentSpec

VERSION = 'lz-public-conditional-1.0.0'
ER_COMPONENTS = ('internal_beta', 'neutrino_ER', 'Xe136', 'tritium_C14',
                 'Xe124', 'Kr83m', 'I125', 'detector_ER', 'Xe127_Xe125')


def published_er_total(background):
    """PREFIT selected science ER yield; explicitly assumed diagonal errors."""
    rows = {r['name']: r for r in background['components']}
    if len(rows) != len(background['components']) or any(n not in rows for n in ER_COMPONENTS):
        raise ValueError('Unique published prefit ER components are required')
    means = np.array([rows[n]['prefit_selected_counts']['science'] for n in ER_COMPONENTS], float)
    sigmas = np.array([rows[n]['science_sigma'] for n in ER_COMPONENTS], float)
    if not np.isfinite(means).all() or not np.isfinite(sigmas).all() or np.any(means < 0) or np.any(sigmas <= 0):
        raise ValueError('Invalid prefit ER estimates')
    return dict(mean=float(means.sum()), sigma=float(np.linalg.norm(sigmas)),
                components=list(ER_COMPONENTS), source=background['source'],
                covariance='assumed diagonal prefit component errors; not published joint covariance')


def constrain_er_total(spec, background, sigma_multiplier=1.):
    if not np.isfinite(sigma_multiplier) or sigma_multiplier <= 0:
        raise ValueError('Positive finite uncertainty multiplier required')
    if spec.linear_auxiliary is not None:
        raise ValueError('Do not overwrite an existing auxiliary constraint')
    names = [p.name for p in spec.parameters if p.name.startswith('er_science_')]
    if not names or (spec.auxiliary and set(names).intersection(spec.auxiliary.names)):
        raise ValueError('Science ER group yields required, without duplicate individual priors')
    # Verify that these parameters really are selected science counts. A naming
    # convention alone is not enough to establish the units of the sum.
    for name in names:
        components = [c for c in spec.components if c.normalization == name]
        if len(components) != 1 or components[0].fractions or not np.isclose(
                sum(components[0].expected_counts['science']), 1., atol=1e-12, rtol=0):
            raise ValueError('ER group parameters must normalize unit selected science shapes')
    rate = published_er_total(background); sigma = rate['sigma']*sigma_multiplier
    d = spec.model_dump(mode='python')
    d['linear_auxiliary'] = dict(names=['science_ER_total'],
        parameter_coefficients=[dict.fromkeys(names, 1.)],
        observation=[rate['mean']], covariance=[[sigma**2]],
        independence='independent_of_event_samples', source=rate['source']+'#Table1-prefit-ER-total')
    d['assumptions'] += (
        f"Science ER total prefit constraint: {rate['mean']} +/- {sigma} selected counts; "
        'component prefit covariance assumed diagonal; aggregate constraint does not constrain tail shape.',)
    return ExperimentSpec.model_validate(d)


def component_bin_counts(spec, values, sample, bin_index):
    """Expected counts in one histogram cell, never an event-origin probability."""
    out = {}
    for c in spec.components:
        fraction = c.fractions.get(sample)
        factor = (fraction.offset+sum(a*values[n] for n,a in fraction.coefficients.items())) if fraction else 1.
        count = values[c.normalization]*factor*c.expected_counts[sample][bin_index]
        if not np.isfinite(count) or count < 0:
            raise ValueError('Invalid component expected count; no clipping')
        key = 'ER' if c.name.startswith('er_') else c.name
        out[key] = out.get(key, 0.)+float(count)
    return out
