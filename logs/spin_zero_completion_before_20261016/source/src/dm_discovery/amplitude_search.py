"""Bounded synthetic search over certified contact coordinates.

This is a deterministic, residual-guided proposer and a random baseline, NOT an
LLM or discovery-significance calculation. The observable is free-fermion CM
angular scattering, not a xenon recoil likelihood. No generated text is run.
"""
import json
from pathlib import Path
import shutil
import numpy as np
from scipy.optimize import differential_evolution
from scipy.special import xlogy
from . import EVALUATOR_VERSION
from .amplitude_space import ElasticPoint, ContactSpec, contact_matrix
from .certified_contacts import CertifiedContacts
from .partial_waves import tree_elastic_check
from .schemas import digest
from .search import source_fingerprint, snapshot_sources, utc

DIRAC_CERTIFICATE_SHA256 = 'd4e0aa318ce12de76b94cef872c01752a1d75e8f7a79ab4cb201c57a8f501ca2'


class AngularExperiment:
    """Fixed, dimensionally explicit synthetic apparatus for checking the search plumbing."""
    def __init__(self, basis):
        self.basis = basis
        self.reference = 10.
        self.points = [ElasticPoint(m_chi=3, m_target=2, momentum=p, cos_theta=z)
                       for p in (.5, 1.5, 3.) for z in np.linspace(-.9, .9, 10)]
        self.delta_omega = 2*np.pi*.2
        self.luminosity_GeV2 = 1e7
        self.background = np.full(len(self.points), 3.)
        self.matrices = np.array([[contact_matrix(ContactSpec(reference_GeV=self.reference, terms=(t,)), k)
                                   for t in basis] for k in self.points])
        self.weights = np.array([self.luminosity_GeV2*self.delta_omega/(64*np.pi**2*k.s) for k in self.points])
        # Used only by the heuristic proposer, not to replace coherent interference.
        self.single_shapes = np.sum(abs(self.matrices)**2, axis=(2, 3))/4*self.weights[:, None]

    def signal(self, indices, coefficients):
        if (len(indices) != len(coefficients) or len(set(indices)) != len(indices)
                or any(i < 0 or i >= len(self.basis) for i in indices) or not np.isfinite(coefficients).all()):
            raise ValueError('Invalid coordinate support or coefficients')
        matrix = np.einsum('a,baij->bij', coefficients, self.matrices[:, indices])
        return np.sum(abs(matrix)**2, axis=(1, 2))/4*self.weights

    def nll(self, observed, indices, coefficients):
        mu = self.background+self.signal(indices, coefficients)
        return float(np.sum(mu-xlogy(observed, mu)))


def choose_support(experiment, observed, history, used):
    """The latest best residual changes the next proposal; finite 36-direction alphabet."""
    if not history:
        return [0], {'reason': 'fixed initial scalar coordinate', 'memory_entries': 0}
    accepted = [x for x in history if x['status'] == 'evaluated']
    best = min(accepted, key=lambda x: x['nll']) if accepted else None
    prediction = (experiment.background+experiment.signal(best['support'], best['coefficients'])
                  if best else experiment.background)
    residual = (observed-prediction)/np.sqrt(prediction)
    shapes = experiment.single_shapes/np.sqrt(prediction[:, None])
    norms = np.linalg.norm(shapes, axis=0)
    scores = np.divide(shapes.T@residual, norms, out=np.full(len(norms), -np.inf), where=norms>0)
    for i in np.argsort(-scores, kind='stable'):
        support = sorted(set(([best['support'][0]] if best else [])+[int(i)]))
        if tuple(support) not in used:
            return support, {'reason': 'largest positive normalized residual overlap among unused supports',
                             'memory_entries': len(history), 'best_history_index': history.index(best) if best else None,
                             'residual_scores': [float(x) if np.isfinite(x) else None for x in scores]}
    raise ValueError('Finite proposal inventory exhausted')


def run_smoke(root, output, *, seed=413, proposals=6, iterations=20):
    if not (1 <= proposals <= 12 and 1 <= iterations <= 40):
        raise ValueError('Smoke budget: <=12 proposals per policy, <=40 DE iterations')
    root, output = Path(root), Path(output)
    source = source_fingerprint(root)
    gate = json.loads((root/'logs/validation_summary.json').read_text())
    if gate['status'] != 'passed' or gate['source_hash'] != source:
        raise ValueError('Current-source full validation is required before this bounded search')
    output.mkdir(parents=True, exist_ok=False)
    snapshot_sources(root, output)
    certificate = CertifiedContacts(root/'data/theory_certificates_v2/dirac_d8.json', DIRAC_CERTIFICATE_SHA256)
    shutil.copy2(root/'data/theory_certificates_v2/dirac_d8.json', output/'contact_certificate.json')
    experiment = AngularExperiment(certificate.basis())
    rng = np.random.default_rng(seed)
    # Deliberate known injection to test plumbing, not independent physical validation.
    truth_indices, truth_h = [0, 9], [.7, -.35]
    observed = rng.poisson(experiment.background+experiment.signal(truth_indices, truth_h))
    dataset = dict(points=[x.model_dump() for x in experiment.points], observed=observed.tolist(),
                   background=experiment.background.tolist(), luminosity_GeV2=experiment.luminosity_GeV2,
                   delta_omega=experiment.delta_omega, truth_support=truth_indices, truth_h=truth_h,
                   meaning='synthetic free-fermion angular bin centres; no nuclear/detector interpretation')
    def dump(name, value):
        (output/name).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    dump('dataset.json', dataset)
    dump('budget.json', dict(seed=seed, proposals_per_policy=proposals, de_maxiter=iterations,
                             de_popsize=6, free_coefficients_per_trial_max=2, coefficient_bounds=[-2, 2],
                             note='This trial budget restricts the run, not the 36-dimensional grammar'))
    result, objective_calls = {}, 0
    for policy in ('residual_guided_heuristic', 'random_baseline'):
        history, used = [], set()
        random_proposer = np.random.default_rng(seed+71)
        for attempt in range(proposals):
            if policy == 'residual_guided_heuristic':
                support, reason = choose_support(experiment, observed, history, used)
            else:
                support = [0] if attempt == 0 else sorted(map(int, random_proposer.choice(36, size=2, replace=False)))
                while tuple(support) in used:
                    support = sorted(map(int, random_proposer.choice(36, size=2, replace=False)))
                reason = {'reason': 'seeded random support; no feedback', 'memory_entries': 0}
            used.add(tuple(support))
            fit = differential_evolution(lambda h: experiment.nll(observed, support, h), [(-2, 2)]*len(support),
                                         maxiter=iterations, popsize=6, seed=seed+attempt, polish=False, workers=1)
            objective_calls += fit.nfev
            spec = ContactSpec(reference_GeV=experiment.reference,
                               terms=tuple(experiment.basis[i].model_copy(update={'h': float(h)}) for i,h in zip(support, fit.x)))
            check = tree_elastic_check(lambda k: contact_matrix(spec, k), 3, 2, [.5, 1.5, 3.], j_max=4, quadrature=16)
            entry = dict(attempt=attempt, support=support, coefficients=fit.x.tolist(), nll=float(fit.fun),
                         status='evaluated' if check['status']=='within_tested_tree_bound' else 'consistency_not_certified',
                         optimizer_status='converged' if fit.success else 'budget_terminated_best_found',
                         objective_calls=fit.nfev, proposal_feedback=reason, unitarity=check)
            history.append(entry)
            dump(f'{policy}_attempt_{attempt:02}.json', entry)
        result[policy] = history
    summary = dict(status='completed', inference_tier='synthetic_test', evaluator_version=EVALUATOR_VERSION,
                   source_hash=source, dataset_hash=digest(dataset), created_at_utc=utc(),
                   counts=dict(independent_contact_directions=36, fits=2*proposals, objective_calls=objective_calls,
                               independent_supports=len({tuple(h['support']) for v in result.values() for h in v}),
                               llm_calls=0, calibration_toys=0, synthetic_datasets=1,
                               initial_spin_matrix_calls=len(experiment.points)*36,
                               unitarity_spin_matrix_calls=2*proposals*3*(16+32+4)),
                   scores={p:min(h['nll'] for h in hs if h['status']=='evaluated') for p,hs in result.items()},
                   claim='bounded integration/self-consistency test; no heuristic-superiority or discovery claim',
                   global_pvalue=None, experiment='free fermion synthetic angular experiment; not LZ',
                   certificate_sha256=DIRAC_CERTIFICATE_SHA256)
    dump('summary.json', summary)
    return summary
