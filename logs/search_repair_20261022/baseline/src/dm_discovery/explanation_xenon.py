"""General scored F-vector -> released XENON1T NR table, with coverage gates."""
import numpy as np
from .physics import recoil_endpoints, C_KMS
from .external_o1 import nuclei
from .f_nuclear import recoil_rate
from .lz_recast import TONNE_YEAR_KG_DAY
from .amplitude_observables import xenon_score

VERSION = 'f-vector-xenon-crosscheck-1.0.0'

def crosscheck(card, release, bank, scale_squared):
    intervals = [recoil_endpoints(card.mass_GeV, n['nuclear_mass_GeV'],
        (card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS, card.delta_keV) for n in nuclei('Xe')]
    intervals = [v for v in intervals if v is not None]
    complete = all(lo >= 1 and hi <= 700 for lo, hi in intervals)
    edges = np.unique(np.r_[np.arange(1., 701.), release.true_edges,
                            [x for interval in intervals for x in interval]])
    edges = edges[(edges >= 1) & (edges <= 700)]
    previous = None; history = []
    for order in (8, 16, 32):
        z, w = np.polynomial.legendre.leggauss(order)
        lo, hi = edges[:-1, None], edges[1:, None]
        energy = ((lo+hi)/2+(hi-lo)*z/2).ravel()
        counts = ((hi-lo)*w/2).ravel()*recoil_rate(card, energy, bank)*TONNE_YEAR_KG_DAY
        ibin = np.searchsorted(release.true_edges, energy, side='right')-1
        inside = (ibin >= 0) & (ibin < len(release.matrix))
        true = np.bincount(ibin[inside], weights=counts[inside], minlength=len(release.matrix))
        selected = release.fold(true); outside = float(counts[~inside].sum())
        current = np.r_[selected, outside]
        error = None if previous is None else float(np.max(abs(current-previous)/
            (1e-10+1e-4*np.maximum(abs(current), abs(previous)))))
        history.append(dict(order=order, scaled_error=error))
        if error is not None and error <= 1:break
        previous = current
    else:raise ArithmeticError('XENON quadrature did not converge')
    prediction = dict(selected_bins=selected, outside_true_count=outside)
    result = xenon_score(prediction, release, scale_squared)
    if not complete:
        result.update(status='missing_nuclear_energy_coverage', full_response_nll=None,
            omitted_nll_absolute_bound=None,
            reason='Kinematic support extends outside validated 1..700 keV; uncomputed rates not set to zero')
    result.update(dataset_hash=release.dataset_hash, version=VERSION, quadrature=history,
        kinematic_intervals_keV=[list(map(float,v)) for v in intervals],
        nuclear_coverage_complete=complete, inference_tier='approximate_recast',
        score_scope='endpoint_crosscheck_not_joint_fit', all_constraints_satisfied=None,
        local_pvalue=None, global_pvalue=None)
    return result
