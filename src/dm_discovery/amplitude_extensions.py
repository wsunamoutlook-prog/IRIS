"""Controlled extensions of the amplitude grammar, with explicit species/order.

These are amplitude evaluators, not new nuclear responses or a generic SM/UV
compiler. No experiment inherits support merely because its free amplitude exists.
"""
import numpy as np
from pydantic import Field, model_validator
from .schemas import Strict
from .amplitude_numerics import t_denominator
from .amplitude_space import (ElasticPoint, METRIC, GAMMA, G5, CLIFFORD, current,
                              _external, regular_term, ScalarPole, subtracted_bubble)


class ClosedChannel(ValueError):
    """Physical channel closed at this specified energy; not a numerical failure."""


class TransitionPoint(Strict):
    m_chi: float = Field(gt=0)
    m_chi_out: float = Field(gt=0)
    m_target: float = Field(gt=0)
    sqrt_s: float = Field(gt=0)
    cos_theta: float = Field(ge=-1, le=1)

    @model_validator(mode="after")
    def thresholds(self):
        if self.sqrt_s < max(self.m_chi, self.m_chi_out)+self.m_target:
            raise ClosedChannel("Initial or final two-body channel is closed")
        return self

    def _p(self, m):
        w, n = self.sqrt_s, self.m_target
        return np.sqrt((w-m-n)*(w+m+n)*(w-m+n)*(w+m-n))/(2*w)

    @property
    def momentum(self):
        return self._p(self.m_chi)

    @property
    def momentum_out(self):
        return self._p(self.m_chi_out)

    @property
    def s(self):
        return self.sqrt_s**2

    @property
    def t(self):
        de = (self.m_chi-self.m_chi_out)*(self.m_chi+self.m_chi_out)/(2*self.sqrt_s)
        p, r = self.momentum, self.momentum_out
        return de**2-(p-r)**2-2*p*r*(1-self.cos_theta)

    def vectors(self):
        p, r, c, n = self.momentum, self.momentum_out, self.cos_theta, self.m_target
        a, b = np.hypot(self.m_chi, p), np.hypot(self.m_chi_out, r)
        x = r*np.sqrt((1-c)*(1+c))
        return np.array([[a, 0, 0, p], [np.hypot(n, p), 0, 0, -p],
                         [b, x, 0, r*c], [np.hypot(n, r), -x, 0, -r*c]])


class VectorPole(Strict):
    mass_GeV: float = Field(gt=0)
    chi_vector: float = 0
    chi_axial: float = 0
    target_vector: float = 0
    target_axial: float = 0

    def matrix(self, point):
        co, ci, no, ni = _external(point)
        jc = current(co, self.chi_vector*GAMMA+self.chi_axial*(GAMMA@G5), ci)
        jn = current(no, self.target_vector*GAMMA+self.target_axial*(GAMMA@G5), ni)
        q = point.vectors()[0]-point.vectors()[2]
        longitudinal = np.kron(np.einsum("m,mij->ij", METRIC*q, jc),
                               np.einsum("m,mij->ij", METRIC*q, jn))
        transverse = sum(g*np.kron(c, n) for g, c, n in zip(METRIC, jc, jn))
        return (transverse-longitudinal/self.mass_GeV**2)/t_denominator(self.mass_GeV,point.t)


CHARGE_PARITY = {"S": 1, "P": 1, "V": -1, "A": 1, "T": -1}


class PointFermionPhotonExchange(Strict):
    """Neutral Dirac DM electromagnetic vertices, a conserved point-target current.

    Gamma^mu = i*mu*sigma^{mu nu}q_nu + d*sigma^{mu nu}q_nu*gamma5
             + a*(t*gamma^mu-q^mu*slash(q))*gamma5.
    mu,d have dimension -1 and a dimension -2. The target coupling includes its
    electric charge. No nucleon Pauli form factor, nuclear response or electroweak
    gauge completion is supplied by this free-amplitude benchmark.
    """
    magnetic_GeV_inv: float = 0
    electric_GeV_inv: float = 0
    anapole_GeV_inv2: float = 0
    target_charge_coupling: float = 1

    def vertex(self, q):
        q = np.asarray(q, float)
        slash = np.einsum('m,mij->ij', METRIC*q, GAMMA)
        dipole = np.einsum('mnij,n->mij', CLIFFORD['T'], METRIC*q)
        t = np.sum(METRIC*q*q)
        return (1j*self.magnetic_GeV_inv*dipole + self.electric_GeV_inv*(dipole@G5)
                + self.anapole_GeV_inv2*((t*GAMMA-q[:, None, None]*slash)@G5))

    def matrix(self, point):
        if not isinstance(point, ElasticPoint):
            raise ValueError('This photon family is restricted to diagonal Dirac elastic scattering')
        if self.target_charge_coupling == 0:
            return np.zeros((4, 4), complex)  # Exact zero current, including a zero pole residue.
        co, ci, no, ni = _external(point)
        jn = current(no, GAMMA, ni)*self.target_charge_coupling
        # Ward conservation cancels the apparent photon pole for pure anapole.
        # Evaluate that identity directly, including t=0, without 0/0 subtraction.
        ja = current(co, GAMMA@G5, ci)
        result = -self.anapole_GeV_inv2*sum(g*np.kron(c, n) for g,c,n in zip(METRIC, ja, jn))
        if self.magnetic_GeV_inv != 0 or self.electric_GeV_inv != 0:
            if point.t == 0:
                raise ValueError('Physical massless forward pole: no infrared prescription declared')
            q = point.vectors()[0]-point.vectors()[2]
            dipole = np.einsum('mnij,n->mij', CLIFFORD['T'], METRIC*q)
            jc = current(co, 1j*self.magnetic_GeV_inv*dipole+self.electric_GeV_inv*(dipole@G5), ci)
            result += sum(g*np.kron(c, n) for g,c,n in zip(METRIC, jc, jn))/(-point.t)
        return result


def majorana_contact_matrix(spec, point):
    """Diagonal Majorana projection on the dark line, elastic target distinguishable.

    Projector (1+C_chi)/2; coefficients refer to the projected amplitude, so there
    is no extra factor two. Exchange the two all-incoming dark legs: k -> -k,
    q,l unchanged and s <-> u. In particular derivatives can make V/T survive;
    simply deleting every V/T-labelled term would be incorrect.
    """
    if not isinstance(point, ElasticPoint):
        raise ValueError("Only one diagonal Majorana species is supported here")
    scale = spec.reference_GeV
    u = 2*(point.m_chi**2+point.m_target**2)-point.s-point.t
    total = np.zeros((4, 4), complex)
    for term in spec.terms:
        eta = CHARGE_PARITY[term.left]*(-1)**term.momenta.count("k")
        dressing = .5*((point.s/scale**2)**term.s_power + eta*(u/scale**2)**term.s_power)
        total += (term.h*regular_term(term, point)/scale**(2+len(term.momenta))*
                  dressing*(point.t/scale**2)**term.t_power)
    return total


class ScalarBubbleExchange(Strict):
    """Complete X-loop contribution at order g_chi*g_N*kappa^2 in scalar exchange.

    A real intermediate scalar X couples with on-shell vertex kappa to the
    exchanged scalar. Other coupling orders (fermion loops, vertex, box) are NOT
    claimed. Real subtraction: Pi_R(0)=Pi_R'(0)=0. M is the zero-momentum mass
    parameter, not a pole mass. Tadpole is subtracted to keep <phi>=0.
    """
    mediator_GeV: float = Field(gt=0)
    intermediate_GeV: float = Field(gt=0)
    kappa_GeV: float
    g_chi: float
    g_target: float

    def self_energy(self, z):
        m = self.intermediate_GeV
        # B0'(0)=1/(6m^2). Use a series near zero to avoid cancellation after subtraction.
        ratio = z/m**2
        if abs(ratio) < 1e-3:
            from math import factorial
            value = sum(ratio**n*factorial(n)**2/(n*factorial(2*n+1)) for n in range(2, 8))
        else:
            value = subtracted_bubble(z, m)-ratio/6
        return self.kappa_GeV**2/(32*np.pi**2)*value

    def coefficients(self, z):
        d = self.mediator_GeV**2-z
        if d == 0:
            raise ValueError("Physical pole: fixed-order expansion is undefined at resonance")
        sigma = self.self_energy(z)
        if abs(sigma/d) > .1:
            raise ValueError("Self-energy expansion exceeds the declared perturbative domain")
        g = self.g_chi*self.g_target
        return dict(tree=g/d, one_loop=g*sigma/d**2, total=g/d+g*sigma/d**2,
                    perturbative_ratio=float(abs(sigma/d)),
                    retained_order="g_chi*g_target*kappa^2; no resummation")

    def matrix(self, point):
        pole = ScalarPole(mass_GeV=self.mediator_GeV, chi_scalar=self.g_chi, target_scalar=self.g_target)
        d = self.mediator_GeV**2-point.t
        coefficients = self.coefficients(point.t)  # enforces domain even for zero external coupling
        return pole.matrix(point)*(1+self.self_energy(point.t)/d)

    def cut_check(self, z):
        """2 Im Pi = (1/2!) integral dPhi_2 |kappa|^2; integrated Phi2=beta/(8pi)."""
        beta = np.sqrt(1-4*self.intermediate_GeV**2/z) if z > 4*self.intermediate_GeV**2 else 0.
        return dict(twice_imaginary_self_energy=float(2*np.imag(self.self_energy(z))),
                    phase_space_cut=self.kappa_GeV**2*beta/(16*np.pi),
                    intermediate_states="X X (identical real scalars)", subtraction="value and slope at zero")
