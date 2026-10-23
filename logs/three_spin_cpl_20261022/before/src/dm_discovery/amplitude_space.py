"""Finite, regular contact coordinates and their correlated 16-component F chart.

Elastic distinguishable massive Dirac fermions only. Units GeV, metric +---,
P=i gamma5, T^{mu nu}=i[gamma^mu,gamma^nu]/2, epsilon_{0123}=+1.
This is an executable kinematic grammar, NOT a unitarity/UV certificate or
an integration into the NR search. No symbolic model strings are executed.
"""
from itertools import combinations, permutations, product
from typing import Literal
import numpy as np
from pydantic import Field, model_validator
from .schemas import Strict

GRAMMAR_VERSION = "elastic-dirac-lorentz-d8-1"
RANK = {"S": 0, "P": 0, "V": 1, "A": 1, "T": 2}
METRIC = np.array([1., -1., -1., -1.])
SIGMA = np.array([[[0, 1], [1, 0]], [[0, -1j], [1j, 0]], [[1, 0], [0, -1]]])
GAMMA = np.array([np.diag([1, 1, -1, -1])] +
                 [np.block([[np.zeros((2, 2)), x], [-x, np.zeros((2, 2))]]) for x in SIGMA])
G5 = 1j * GAMMA[0] @ GAMMA[1] @ GAMMA[2] @ GAMMA[3]
CLIFFORD = {"S": np.eye(4), "P": 1j * G5, "V": GAMMA,
            "A": GAMMA @ G5,
            "T": np.array([[.5j * (a @ b - b @ a) for b in GAMMA] for a in GAMMA])}
EPSILON = np.zeros((4, 4, 4, 4))
for _p in permutations(range(4)):
    EPSILON[_p] = (-1) ** sum(_p[i] > _p[j] for i in range(4) for j in range(i + 1, 4))


class ElasticPoint(Strict):
    m_chi: float = Field(gt=0)
    m_target: float = Field(gt=0)
    momentum: float = Field(ge=0)
    cos_theta: float = Field(ge=-1, le=1)

    def vectors(self):
        p, c = self.momentum, self.cos_theta
        e, f = np.hypot(self.m_chi, p), np.hypot(self.m_target, p)
        r = p * np.sqrt((1 - c) * (1 + c))
        return np.array([[e, 0, 0, p], [f, 0, 0, -p],
                         [e, r, 0, p*c], [f, -r, 0, -p*c]])

    @property
    def s(self):
        return float((np.hypot(self.m_chi, self.momentum) +
                      np.hypot(self.m_target, self.momentum)) ** 2)

    @property
    def t(self):
        return -2 * self.momentum**2 * (1 - self.cos_theta)


class ContactTerm(Strict):
    left: Literal["S", "P", "V", "A", "T"]
    right: Literal["S", "P", "V", "A", "T"]
    momenta: tuple[Literal["k", "l", "q"], ...] = Field(default=(), max_length=2)
    # Slots: left Lorentz indices, right indices, then one per momentum.
    pairs: tuple[tuple[int, int], ...] = ()
    epsilon: tuple[int, ...] = ()
    s_power: int = Field(default=0, ge=0, le=1, strict=True)
    t_power: int = Field(default=0, ge=0, le=1, strict=True)
    h: float = 1.0  # real dimensionless coefficient; q factors carry i for Hermiticity

    @model_validator(mode="after")
    def contraction(self):
        n = RANK[self.left] + RANK[self.right] + len(self.momenta)
        used = [i for pair in self.pairs for i in pair] + list(self.epsilon)
        if len(self.epsilon) not in (0, 4) or sorted(used) != list(range(n)):
            raise ValueError("Each Lorentz slot must occur once in a metric pair or one epsilon")
        if len(self.momenta) + 2 * (self.s_power + self.t_power) > 2:
            raise ValueError("Contact derivative grade exceeds d_op <= 8")
        return self

    @property
    def operator_dimension(self):
        return 6 + len(self.momenta) + 2 * (self.s_power + self.t_power)


class ContactSpec(Strict):
    reference_GeV: float = Field(gt=0)
    terms: tuple[ContactTerm, ...] = Field(min_length=1, max_length=64)


def _pairings(slots):
    if not slots:
        yield ()
    else:
        a = slots[0]
        for b in slots[1:]:
            for rest in _pairings(tuple(x for x in slots if x not in (a, b))):
                yield ((a, b),) + rest


def contact_generators():
    """Finite redundant Lorentz generating set; no quotient/rank certificate.

    Includes zero/repeated/on-shell-related terms. Counts are NOT independent
    structures. Derivative placements use three independent external momenta.
    A maximum of 64 terms is a per-candidate resource prior, not completeness.
    """
    for left, right in product(RANK, repeat=2):
        for degree in range(3):
            for momenta in product(("k", "l", "q"), repeat=degree):
                n = RANK[left] + RANK[right] + degree
                if n % 2:
                    continue
                for eps in [()] + list(combinations(range(n), 4)):
                    for pairs in _pairings(tuple(x for x in range(n) if x not in eps)):
                        for sp, tp in ((0, 0), (1, 0), (0, 1)) if degree == 0 else ((0, 0),):
                            yield ContactTerm(left=left, right=right, momenta=momenta,
                                              pairs=pairs, epsilon=eps, s_power=sp, t_power=tp)


def spinors(p, mass):
    """Columns are canonical spin states, ubar u=2m; positive energy only."""
    return np.sqrt(p[0] + mass) * np.vstack((np.eye(2),
           np.einsum("i,ijk->jk", p[1:], SIGMA) / (p[0] + mass)))


def current(out, matrix, incoming):
    return np.einsum("oi,...ij,jk->...ok", out.conj().T @ GAMMA[0], matrix, incoming)


def _external(point):
    p1, p2, p3, p4 = point.vectors()
    return (spinors(p3, getattr(point, "m_chi_out", point.m_chi)), spinors(p1, point.m_chi),
            spinors(p4, point.m_target), spinors(p2, point.m_target))


def regular_term(term, point):
    """Unnormalized local tensor (mass dimension 2+n_mom), no chart inversion."""
    co, ci, no, ni = _external(point)
    rl, rr = RANK[term.left], RANK[term.right]
    n = rl + rr + len(term.momenta)
    labels = list("abcdef"[:n])
    for a, b in term.pairs:
        labels[b] = labels[a]
    args = [current(co, CLIFFORD[term.left], ci), current(no, CLIFFORD[term.right], ni)]
    subs = ["".join(labels[:rl]) + "ij", "".join(labels[rl:rl+rr]) + "kl"]
    p1, p2, p3, p4 = point.vectors()
    mom = {"k": p1+p3, "l": p2+p4, "q": p1-p3}
    for j, key in enumerate(term.momenta):
        args.append(mom[key]); subs.append(labels[rl+rr+j])
    for a, _ in term.pairs:
        args.append(METRIC); subs.append(labels[a])
    if term.epsilon:
        args.append(EPSILON); subs.append("".join(labels[a] for a in term.epsilon))
    return (1j ** term.momenta.count("q") *
            np.einsum(",".join(subs) + "->ikjl", *args).reshape(4, 4))


def contact_matrix(spec, point):
    scale = spec.reference_GeV
    return sum(term.h * regular_term(term, point) / scale ** (2+len(term.momenta)) *
               (point.s/scale**2)**term.s_power * (point.t/scale**2)**term.t_power
               for term in spec.terms)


def chart(point):
    """Row-major X_i N_j columns (each mass dimension 2), no spin sum."""
    co, ci, no, ni = _external(point)
    p1, p2, p3, p4 = point.vectors()
    def slash(v):
        return np.einsum("m,mij->ij", METRIC*v, GAMMA)
    x = slash(p2+p4)/(2*point.m_target)
    y = slash(p1+p3)/(point.m_chi+getattr(point, "m_chi_out", point.m_chi))
    xc = [current(co, g, ci) for g in (np.eye(4), 1j*G5, x, x@G5)]
    nc = [current(no, g, ni) for g in (np.eye(4), 1j*G5, y, y@G5)]
    return np.column_stack([np.kron(a, b).ravel() for a in xc for b in nc])


def project_f(matrix, point, condition_limit=1e8):
    """Exact pointwise coordinate solve, NOT a fit/analytic coverage proof.

    The regular matrix remains authoritative at bad charts. Never regularize,
    drop spin entries, or turn a coordinate failure into a physical exclusion.
    """
    matrix = np.asarray(matrix, complex)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ArithmeticError("Invalid full spin matrix; cannot assess this candidate")
    b = chart(point)
    norms = np.linalg.norm(b, axis=0)
    if np.any(norms == 0):
        return dict(status="coordinate_singular", F=None, condition=None, relative_error=None)
    bn = b / norms
    condition = float(np.linalg.cond(bn))
    if not np.isfinite(condition) or condition > condition_limit:
        return dict(status="coordinate_ill_conditioned", F=None, condition=condition if np.isfinite(condition) else None,
                    relative_error=None)
    f = np.linalg.solve(bn, matrix.ravel()) / norms
    error = float(np.linalg.norm(b@f-matrix.ravel()) / max(np.linalg.norm(matrix), 1e-300))
    if error > 1e-8:
        raise ArithmeticError("F reconstruction failed; numerical failure, not physical rejection")
    return dict(status="ok", F=f, condition=condition, relative_error=error)


def aa_f(point, g):
    """Analytic six correlated AA coefficients from proposal appendix.

    Only a generic-chart identity; use regular_term for physical evaluation.
    """
    m, n, s, t = point.m_chi, point.m_target, point.s, point.t
    u = s-m*m-n*n
    d = 2*s*point.momentum**2*(1+point.cos_theta)  # lambda+s*t without subtraction
    if t*d == 0:
        raise ValueError("AA chart singular: use the regular spin matrix")
    f = np.zeros(16, complex)
    f[0] = -g*m*n*(2*u+t)**2/(t*d)
    f[2] = g*m*m*(2*u+t)*(4*n*n-t)/(t*d)
    f[8] = g*n*n*(4*m*m-t)*(2*u+t)/(t*d)
    f[10] = -g*m*n*(4*m*m-t)*(4*n*n-t)/(t*d)
    f[5] = 4*g*m*n/t
    f[15] = g*m*n*(2*u+t)/d
    return f


class ScalarPole(Strict):
    mass_GeV: float = Field(gt=0)
    chi_scalar: float = 0
    chi_pseudo: float = 0
    target_scalar: float = 0
    target_pseudo: float = 0

    def f(self, point):
        from .amplitude_numerics import t_denominator
        f = np.zeros(16, complex)
        f[[0, 1, 4, 5]] = np.outer([self.chi_scalar, self.chi_pseudo],
                                   [self.target_scalar, self.target_pseudo]).ravel() / t_denominator(self.mass_GeV,point.t)
        return f

    def matrix(self, point):
        return (chart(point) @ self.f(point)).reshape(4, 4)


def subtracted_bubble(z, mass):
    """B0(z;m,m)-B0(0;m,m), upper rim, no UV pole or arbitrary complex function.

    Isolated master integral only: not a complete loop amplitude or certified
    candidate. Analytic Im B0 = pi sqrt(1-4m^2/z) above threshold.
    """
    from scipy.integrate import quad
    if not np.isfinite([z, mass]).all() or mass <= 0:
        raise ValueError("Finite invariant and positive internal mass required")
    cuts = []
    if z >= 4*mass**2:
        beta = np.sqrt(max(0, 1-4*mass**2/z))
        cuts = sorted(set(((1-beta)/2, (1+beta)/2)))
    def logarithm(x):
        a = z*x*(1-x)/mass**2
        # log1p preserves the small spacelike transfer limit relevant to DD.
        return np.log1p(-a) if a < 1 else np.log(a-1)
    real = -quad(logarithm, 0, 1,
                 points=cuts, epsabs=1e-10, epsrel=1e-10)[0]
    imaginary = np.pi*np.sqrt(1-4*mass**2/z) if z > 4*mass**2 else 0.
    return complex(real, imaginary)
