"""Bounded DE of amplitude-first contact combinations on the frozen LZ model.

DE profiles the original likelihood at each point. Expensive full partial-wave
checks are deferred: trial values are SCREENING scores, never final rewards.
Finalists must pass LatestFEvaluator without a physics shortcut. No network.
"""
from pathlib import Path
import json
import time
import numpy as np
from pydantic import Field, model_validator
from scipy.optimize import differential_evolution
from scipy.special import logsumexp
from .schemas import Strict, digest
from .f_grammar import FCandidate, FBlock, Expression
from .f_matching import compile_nr, matching_audit
from .f_energy import integrated_weights
from .f_nuclear import write, sha
from .f_lz_latest import LatestFEvaluator, kernel_contract
from .lz_ec_measured import LogTensor
from .amplitude_lz_evaluator import load_prepared
from .search import source_fingerprint, snapshot_sources
from .storage import run_lock
from . import EVALUATOR_VERSION

VERSION = 'f-combination-de-1.0.0'


class Atom(Strict):
    block: FBlock
    power: int = Field(default=0, ge=0, le=6)
    scale: float = Field(default=1., gt=0)

    @model_validator(mode='after')
    def bare(self):
        one = {(0, 0): 1.}
        if self.block.proton.polynomial() != one or self.block.neutron.polynomial() != one:
            raise ValueError('Atom must be bare; all continuous dressing belongs to parameters')
        return self


class Family(Strict):
    name: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,49}$')
    atoms: tuple[Atom, ...] = Field(min_length=2, max_length=4)
    reference_GeV: float = Field(default=.25, gt=0)
    # Anchor coefficient = 1 fixes an otherwise redundant overall scale.
    bounds: tuple[tuple[float, float], ...]
    initial: tuple[float, ...]
    seed: int = Field(ge=0)
    population: int = Field(default=12, ge=8, le=32)
    generations: int = Field(default=4, ge=1, le=20)

    @property
    def names(self):
        return ['log10_mass_GeV', 'delta_keV', 'neutron_proton_ratio'] + [
            f'relative_{j}' for j in range(1, len(self.atoms))] + ['slope']

    @model_validator(mode='after')
    def valid(self):
        if len(self.bounds) != len(self.names) or len(self.initial) != len(self.names):
            raise ValueError('Parameter length mismatch')
        if any(not np.isfinite([a, b, x]).all() or not a < b or not a <= x <= b
               for (a, b), x in zip(self.bounds, self.initial)):
            raise ValueError('Invalid finite bounds/initial point')
        if self.bounds[0][0] < np.log10(500) or self.bounds[0][1] > np.log10(5000):
            raise ValueError('Mass outside supported schema')
        if self.bounds[1][0] < -400 or self.bounds[1][1] > 400:
            raise ValueError('Splitting outside supported schema')
        return self

    def card(self, x):
        x = np.asarray(x, float)
        if x.shape != (len(self.names),) or not np.isfinite(x).all():
            raise ValueError('Invalid parameter vector')
        if np.any(x < np.array(self.bounds)[:, 0]) or np.any(x > np.array(self.bounds)[:, 1]):
            raise ValueError('Parameter outside declared bounds')
        const = lambda v: Expression(op='constant', value=float(v))
        xx = Expression(op='x')
        dressing = Expression(op='add', args=(const(1), Expression(op='multiply', args=(const(x[-1]), xx))))
        blocks = []
        for j, a in enumerate(self.atoms):
            weight = a.scale * (1. if j == 0 else x[2+j])
            # Each atom has its own fixed power; only the first has an additional
            # continuously optimized 1+b*x. This is a declared finite family.
            factors = [const(weight), Expression(op='power', power=a.power, args=(xx,))]
            if j == 0:
                factors.append(dressing)
            p = Expression(op='multiply', args=tuple(factors))
            n = Expression(op='multiply', args=(const(x[2]), p))
            blocks.append(a.block.model_copy(update={'proton': p, 'neutron': n}))
        return FCandidate(name=self.name, mass_GeV=float(10**x[0]), delta_keV=float(x[1]),
                          reference_GeV=self.reference_GeV, blocks=tuple(blocks))


class Round(Strict):
    number: int = Field(ge=1, le=3)
    parent_memory_hash: str
    strategy: str
    families: tuple[Family, ...] = Field(min_length=1, max_length=4)
    finalists_per_family: int = Field(default=2, ge=1, le=3)
    penalty: float = .15

    @model_validator(mode='after')
    def fixed_policy(self):
        if self.penalty != .15 or len({f.name for f in self.families}) != len(self.families):
            raise ValueError('Fixed penalty and distinct family names required')
        if sum((f.generations+1)*f.population for f in self.families) > 400:
            raise ValueError('Round exceeds predeclared 400-screen ceiling')
        return self


class CachedSignal:
    """Same quadrature, kernels and log interpolation as signal_bank; RAM only.

    Removing exact-zero weights before logsumexp is an algebraic identity.
    No interpolation in physical parameters, clipping or surrogate fit is used.
    """
    def __init__(self, evaluator):
        self.evaluator = evaluator
        root, path = evaluator.root, evaluator.kernels
        manifest = json.loads((path/'manifest.json').read_text())
        if manifest['contract'] != kernel_contract(root):
            raise ValueError('Kernel contract changed')
        rows = []
        for i in range(7):
            for j in range(7):
                p = path/f'node_{i}_{j}.npy'
                if sha(p) != manifest['hashes'][p.name]:
                    raise ValueError('Signal kernel changed')
                rows.append(np.load(p))
        self.kernels = np.array(rows)
        self.energy = load_prepared(root/'benchmarks/amplitude_campaign_20261011', 'moment_baseline')['nr_energy']
        self.acceptance = np.exp(logsumexp(self.kernels[24], axis=(1, 2)))

    def __call__(self, card):
        w, audit, _ = integrated_weights(card, self.evaluator.spinbank, self.energy, self.acceptance)
        keep = w > 0
        if np.any(w < 0) or not np.any(keep):
            raise ArithmeticError('Invalid nonnegative integration weights')
        rows, counts = [], []
        lw = np.log(w[keep])[:, None, None]
        for kernel in self.kernels:
            value = logsumexp(kernel[keep]+lw, axis=0)
            total = logsumexp(value)
            rows.append(value-total)
            counts.append(float(np.exp(total)*220*4710))
        count = counts[24]
        if np.max(abs(np.array(counts)/count-1)) > 1e-10:
            raise ArithmeticError('Gain-dependent normalization changed')
        audit['reference_selected_count'] = count
        shape = (7, 7)+rows[0].shape
        return LogTensor(np.array(rows).reshape(shape), 2), audit


def _append(path, value):
    with Path(path).open('a') as stream:
        stream.write(json.dumps(value, allow_nan=False)+'\n')
        stream.flush()


def read_memory(out):
    path = Path(out)/'memory.json'
    return json.loads(path.read_text()) if path.exists() else dict(rounds=[], families=[])


def run_round(root, out, proposal):
    root, out = Path(root).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with run_lock(out):
        validation_path = root/'logs/validation_summary.json'
        validation = json.loads(validation_path.read_text())
        if validation.get('status') != 'passed' or validation.get('source_hash') != source_fingerprint(root):
            raise ValueError('Run required validation first; source validation is stale or failed')
        memory = read_memory(out)
        rd = out/f'round_{proposal.number:02d}'
        if rd.exists():
            raise ValueError('Round already reserved; never restart or reset a consumed budget')
        if len(memory['rounds'])+1 != proposal.number or digest(memory) != proposal.parent_memory_hash:
            raise ValueError('Wrong round or stale feedback memory')
        e = LatestFEvaluator(root, root/'benchmarks/f_signal_kernels_20261013', root/'benchmarks/f_spin_bank_20261013')
        contract = dict(version=VERSION, source_hash=source_fingerprint(root), evaluator_version=EVALUATOR_VERSION,
                        likelihood=e.contract, profile='same nuisance profile, partial waves deferred to final verification',
                        maximum_DE_evaluations=1200, maximum_full_evaluator_calls=40,
                        external_api_calls=0, toys=0)
        cp = out/'contract.json'
        if cp.exists():
            if json.loads(cp.read_text()) != contract:
                raise ValueError('Source/data/evaluator changed; use a new campaign')
        else:
            write(cp, contract)
            snapshot_sources(root, out)
        rd.mkdir()
        write(rd/'proposal.json', proposal.model_dump(mode='json'))
        write(rd/'context.json', dict(memory=memory, memory_hash=digest(memory), contract=contract))
        cached = CachedSignal(e)
        null_calls = []
        def null_profile(engine, fixed, warm):
            result = engine.profile(fixed, warm=warm)
            null_calls.append(result)
            return result
        e.validated_null(null_profile, rd)
        warm = e.null['evaluation']['parameters']
        results = []
        for family in proposal.families:
            fd = rd/family.name
            fd.mkdir()
            write(fd/'definition.json', family.model_dump(mode='json'))
            trials = []
            profile_calls = 0
            def objective(x):
                nonlocal profile_calls
                call = len(trials)+1
                if call > family.population*(family.generations+1):
                    raise RuntimeError('DE call budget exhausted')
                start = time.monotonic()
                row = dict(call=call, x=np.asarray(x).tolist(), parameters=dict(zip(family.names, map(float, x))))
                _append(fd/'reservations.jsonl', row)
                try:
                    card = family.card(x)
                    coef, _ = compile_nr(card)
                    nr = matching_audit(card, coef)
                    signal, forward = cached(card)
                    engine = e.make(signal)
                    attempts = []
                    for initial in (warm, None):
                        fit = engine.profile(warm=initial, max_evaluations=1200)
                        profile_calls += 1
                        attempts.append(dict(converged=fit['converged'], kkt=fit['kkt'],
                                             optimizer_evaluations=fit['optimizer_evaluations'], message=fit['message']))
                        if fit['converged']:
                            break
                    row['profiles'] = attempts
                    if not fit['converged']:
                        raise ArithmeticError('Nuisance profile unresolved after two bounded starts')
                    nll = fit['evaluation']['nll']
                    gain = 2*(e.null['evaluation']['nll']-nll)
                    if gain < -1e-6:
                        raise ArithmeticError('Alternative profile worse than nested null')
                    score = max(0., gain)-proposal.penalty*card.complexity()['score']
                    row.update(status='screened_not_unitarity_certified', screening_score=score, final_reward=None,
                               nll=nll, improvement=gain, reference_count=forward['reference_selected_count'],
                               nr_remainder=nr['maximum_relative_error'], complexity=card.complexity(),
                               fitted_parameters=fit['evaluation']['parameters'], candidate=card.model_dump(mode='json'))
                    value = -score
                except (ValueError, NotImplementedError, ArithmeticError) as exc:
                    row.update(status='unsupported' if isinstance(exc, NotImplementedError) else 'numerical_or_validation_unresolved',
                               reason=str(exc), screening_score=None, final_reward=None)
                    value = 1e6  # optimizer-only barrier, never a likelihood or physical exclusion
                row['seconds'] = time.monotonic()-start
                trials.append(row)
                _append(fd/'trials.jsonl', row)
                print(json.dumps(dict(round=proposal.number, family=family.name, call=call,
                                      status=row['status'], screening_score=row.get('screening_score'))), flush=True)
                return value
            rng = np.random.default_rng(family.seed)
            bounds = np.asarray(family.bounds)
            population = rng.uniform(bounds[:, 0], bounds[:, 1], (family.population, len(bounds)))
            population[0] = family.initial
            de = differential_evolution(objective, family.bounds, init=population, rng=rng,
                                        maxiter=family.generations, polish=False, tol=0, atol=0,
                                        updating='immediate', workers=1)
            valid = sorted((r for r in trials if r['screening_score'] is not None),
                           key=lambda r:r['screening_score'], reverse=True)
            unique = []
            seen = set()
            for r in valid:
                identity = digest(r['candidate'])
                if identity not in seen:
                    unique.append(r)
                    seen.add(identity)
            finals = []
            for j, r in enumerate(unique[:proposal.finalists_per_family]):
                target = fd/f'final_{j+1:02d}'
                card = FCandidate.model_validate(r['candidate'])
                try:
                    result = e.evaluate(card, target, proposal.penalty)
                    if result.get('reward') is not None and abs(result['reward']-r['screening_score']) > 1e-3:
                        result['screen_to_final_difference'] = result['reward']-r['screening_score']
                except (ValueError, NotImplementedError, ArithmeticError) as exc:
                    result = dict(status='unresolved_final', reward=None, reason=str(exc), **e.contract)
                write(fd/f'final_{j+1:02d}_result.json', result)
                finals.append(dict(trial=r['call'], parameters=r['parameters'], x=r['x'],
                                   candidate=r['candidate'], result=result))
            scored = [f for f in finals if f['result'].get('reward') is not None]
            summary = dict(name=family.name, definition=family.model_dump(mode='json'),
                           DE_calls=len(trials), DE_success=bool(de.success), DE_message=str(de.message),
                           converged_global_optimum=False, screening_profiles=profile_calls,
                           screened=sum(r['screening_score'] is not None for r in trials),
                           optimizer_objective_calls=sum(p['optimizer_evaluations'] for r in trials for p in r.get('profiles', [])),
                           full_evaluator_calls=len(finals), finalists=finals,
                           best=max(scored, key=lambda f:f['result']['reward']) if scored else None)
            write(fd/'summary.json', summary)
            results.append(summary)
        memory['families'].extend(results)
        memory['rounds'].append(dict(number=proposal.number, strategy=proposal.strategy,
                                     parent_memory_hash=proposal.parent_memory_hash,
                                     proposal_hash=digest(proposal.model_dump(mode='json')), null_profile_calls=len(null_calls)))
        write(rd/'completion.json', dict(memory_hash=digest(memory), memory=memory))
        write(out/'memory.json', memory)
        write(out/'summary.json', dict(contract=contract, memory_hash=digest(memory), rounds=len(memory['rounds']),
                                      DE_calls=sum(f['DE_calls'] for f in memory['families']),
                                      full_evaluator_calls=sum(f['full_evaluator_calls'] for f in memory['families']),
                                      finalists=[f['best'] for f in memory['families'] if f['best']],
                                      local_pvalue=None, global_pvalue=None))
        return results
