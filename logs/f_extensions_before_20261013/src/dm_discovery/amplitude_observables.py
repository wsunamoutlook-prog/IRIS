"""Amplitude-first bridge for a DECLARED density-response subspace.

The full certified contact grammar remains in certified_contacts. This bridge
scores scalar-bilinear t-polynomials (d<=8), factorized scalar poles and one
specified scalar self-energy contribution, plus the existing elementary-vector
reference. It does not silently map other spin structures to O1.
"""
from typing import Literal
import numpy as np
from pydantic import Field, model_validator

from .schemas import Strict, Halo, digest
from .amplitude_space import ContactTerm, regular_term, project_f
from .amplitude_extensions import ScalarBubbleExchange
from .cross_scale import VectorBenchmark
from .external_o1 import nuclei, check_model, quadrature
from .physics import (GEV2_CM2, KEV_GEV, C_CMS, DAY_SECONDS, eta,
                      helm_squared, vmin)
from .lz_recast import TONNE_YEAR_KG_DAY
from .xenon_likelihood import ResponseDomainError

VERSION = "amplitude-density-forward-1.0.0"


class DensityAmplitude(Strict):
    """A finite F-card; not an arbitrary expression or a Lagrangian compiler.

    Scalar F_N(t)=c_ref*r_N*(a0+a1*(-t)/q_ref^2), or a physical propagator
    normalized to c_ref at t=0. Thus [F]=-2, [A_SS]=2 and [M]=0.
    r_p=1, r_n=neutron_ratio; no chart denominator is a physical mediator.
    Delta>0 specifies a Hermitian Dirac transition and real inverse coupling.
    """
    form: Literal['polynomial', 'scalar_pole', 'scalar_loop', 'vector_quark']
    mass_GeV: float = Field(default=1000., ge=500, le=5000)
    delta_keV: float = Field(default=0., ge=0, le=400)
    coefficient_GeV_minus2: float = Field(default=1e-8, gt=0, le=1e-3)
    neutron_ratio: float = Field(default=1., ge=-4, le=4)
    polynomial: tuple[float, float] = (1., 0.)
    q_reference_GeV: float = Field(default=.25, gt=0)
    mediator_GeV: float | None = Field(default=None, ge=.05)
    intermediate_GeV: float | None = Field(default=None, ge=.05)
    kappa_GeV: float | None = Field(default=None, ge=0)
    elementary: VectorBenchmark | None = None
    halo: Halo = Halo()

    @model_validator(mode='after')
    def domain(self):
        check_model(self.mass_GeV, self.delta_keV, self.halo)
        if max(abs(x) for x in self.polynomial) > 16 or not any(self.polynomial):
            raise ValueError('Finite nonzero polynomial card required')
        if self.form == 'polynomial':
            if any(x is not None for x in (self.mediator_GeV, self.intermediate_GeV,
                                            self.kappa_GeV, self.elementary)):
                raise ValueError('No ignored poles/loops/elementary card in a contact')
        elif self.form in ('scalar_pole', 'scalar_loop'):
            if self.mediator_GeV is None or self.polynomial != (1., 0.) or self.elementary is not None:
                raise ValueError('Scalar exchange requires a declared pole and no polynomial dressing')
            if self.form == 'scalar_loop':
                if self.intermediate_GeV is None or self.kappa_GeV is None:
                    raise ValueError('Declare intermediate states and their three-point coupling')
            elif self.intermediate_GeV is not None or self.kappa_GeV is not None:
                raise ValueError('Unused loop metadata')
        else:
            if self.elementary is None or self.mass_GeV != self.elementary.m_chi_GeV or self.delta_keV != 0:
                raise ValueError('Shared elementary vector benchmark is elastic with a common mass')
            if self.neutron_ratio != 1 or self.polynomial != (1., 0.) or any(
                x is not None for x in (self.mediator_GeV, self.intermediate_GeV, self.kappa_GeV)):
                raise ValueError('Elementary vector charges cannot be overridden')
            if self.coefficient_GeV_minus2 != 1e-8:
                raise ValueError('Nucleon coefficient is derived from elementary parameters, not an independent input')
        if self.form != 'polynomial' and self.q_reference_GeV != .25:
            raise ValueError('No ignored polynomial reference scale for exchange candidates')
        return self

    @property
    def identity(self):
        return digest(self.model_dump(mode='json'))

    @property
    def reference_coupling(self):
        return self.elementary.nucleon_c1()['proton'] if self.elementary else self.coefficient_GeV_minus2

    def loop(self):
        if self.form != 'scalar_loop':
            raise ValueError('Not a loop candidate')
        # Factorized real three-point residues at the specified coupling order.
        residue = self.coefficient_GeV_minus2*self.mediator_GeV**2
        return ScalarBubbleExchange(mediator_GeV=self.mediator_GeV,
            intermediate_GeV=self.intermediate_GeV, kappa_GeV=self.kappa_GeV,
            g_chi=np.sqrt(residue), g_target=np.sqrt(residue))

    def f(self, t, nucleon='proton'):
        t = np.asarray(t, float)
        if nucleon not in ('proton', 'neutron') or not np.isfinite(t).all() or np.any(t > 0):
            raise ValueError('Only finite spacelike/zero t and declared nucleons in this bridge')
        if self.form == 'polynomial':
            a, b = self.polynomial
            value = self.coefficient_GeV_minus2*(a-b*t/self.q_reference_GeV**2)
        elif self.form == 'scalar_loop':
            loop = self.loop()
            value = np.array([loop.coefficients(float(z))['total'] for z in t.ravel()]).reshape(t.shape)
            if np.any(np.abs(value.imag) > 1e-13*np.maximum(np.abs(value.real), 1e-300)):
                raise ArithmeticError('Spurious absorptive part at spacelike momentum')
            value = value.real
        else:
            mass = self.elementary.mediator_GeV if self.elementary else self.mediator_GeV
            value = self.reference_coupling*mass**2/(mass**2-t)
        return value*(self.neutron_ratio if nucleon == 'neutron' else 1.)

    def matrix(self, point, nucleon='proton'):
        masses = sorted([point.m_chi, getattr(point, 'm_chi_out', point.m_chi)])
        required = [self.mass_GeV, self.mass_GeV+self.delta_keV*1e-6]
        if not np.allclose(masses, required, rtol=0, atol=1e-10):
            raise ValueError('External states differ from the amplitude card')
        term = ContactTerm(left='V', right='V', pairs=((0, 1),)) if self.elementary else ContactTerm(left='S', right='S')
        return self.f(point.t, nucleon)*regular_term(term, point)

    def f_vector(self, point, nucleon='proton'):
        if self.elementary:
            return project_f(self.matrix(point, nucleon), point)
        # In this chart SS is exactly direction zero, including chart limits.
        f = np.zeros(16, complex); f[0] = self.f(point.t, nucleon)
        return dict(status='analytic', F=f, relative_error=0., dimension=-2)

    def metadata(self):
        return dict(card_hash=self.identity, version=VERSION, spin_DM=.5,
            external_channel='Dirac transition' if self.delta_keV else 'elastic Dirac',
            amplitude='F_SS^N(t) (ubar_b u_a)(ubar_N u_N)' if not self.elementary else
                      'shared vector chi-q amplitude -> LO conserved nucleon charges',
            F_dimension=-2, spin_structure_dimension=2, amplitude_dimension=0,
            formula=(f'{self.coefficient_GeV_minus2} * r_N * ({self.polynomial[0]} '
                     f'+ {self.polynomial[1]}*(-t)/{self.q_reference_GeV**2})') if self.form=='polynomial'
                else 'c_ref*r_N*M^2/(M^2-t)' + (' * (1+Pi_R(t)/(M^2-t))' if self.form=='scalar_loop' else ''),
            local_dimension_ceiling=(8 if self.polynomial[1] else 6) if self.form=='polynomial' else None,
            pole_kind='physical_factorized' if self.form!='polynomial' else None,
            loop_order=1 if self.form=='scalar_loop' else 0,
            subtraction='Pi_R(0)=Pi_R_prime(0)=0' if self.form=='scalar_loop' else None,
            matching='leading O1 coefficient c1^N(t)=F_N(t); retain full t dependence',
            omitted='subleading nucleon spin/velocity operators, finite-q nucleon form factors, nuclear many-body errors',
            nuclear_response='natural isotopes, phenomenological coherent Helm',
            full_SM_or_UV_certificate=False, all_spin_half_amplitudes_supported=False)


def recoil_rate(card, energy, target='Xe'):
    """Leading O1 density response with isotope-dependent t, amplitudes squared last.

    F(t) may NOT be evaluated once with an averaged target mass. Opposite-sign
    nucleon amplitudes and polynomial nodes remain coherent before squaring.
    """
    energy = np.asarray(energy, float)
    if energy.ndim != 1 or not np.isfinite(energy).all() or np.any(energy <= 0) or np.any(energy > 4000):
        raise ValueError('True recoil energy domain (0,4000] keV')
    check_model(card.mass_GeV, card.delta_keV, card.halo)
    rate = np.zeros_like(energy)
    for nu in nuclei(target):
        ma, a, z = nu['nuclear_mass_GeV'], nu['A'], nu['Z']
        q2 = 2*ma*energy*KEV_GEV
        coherent = z*card.f(-q2, 'proton')+(a-z)*card.f(-q2, 'neutron')
        rate += (nu['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS
                 *GEV2_CM2*KEV_GEV*ma/(2*np.pi)*coherent**2*helm_squared(np.sqrt(q2), a)
                 *eta(vmin(energy, card.mass_GeV, ma, card.delta_keV), card.halo))
    if not np.isfinite(rate).all() or np.any(rate < 0):
        raise ArithmeticError('Invalid rate; never clip or take abs of a nuclear response')
    return rate


def xenon_prediction(card, release, order=32):
    e, w = quadrature('Xe', card.mass_GeV, card.delta_keV, card.halo, order,
                      extra=release.true_edges)
    weights = w*recoil_rate(card, e)*TONNE_YEAR_KG_DAY
    bins = np.searchsorted(release.true_edges, e, side='right')-1
    inside = (bins >= 0) & (bins < 277)
    true = np.bincount(bins[inside], weights=weights[inside], minlength=277)
    return dict(selected_bins=release.fold(true), outside_true_count=float(weights[~inside].sum()),
                inside_true_count=float(true.sum()), dataset_hash=release.dataset_hash)


def xenon_score(prediction, release, amplitude_scale_squared):
    a = float(amplitude_scale_squared)
    if not np.isfinite(a) or a < 0:
        raise ValueError('Finite nonnegative amplitude squared required')
    signal = a*np.asarray(prediction['selected_bins'])
    outside = a*prediction['outside_true_count']
    try:
        nll = release.nll(signal)
    except ResponseDomainError as exc:
        return dict(status='likelihood_table_unsupported', reason=str(exc), nll=None,
                    full_response_nll=None, global_pvalue=None)
    bound = release.missing_response_bound(signal, outside)
    supported = bound is not None and bound <= .01
    return dict(status='bounded_response' if supported else 'missing_high_or_low_energy_response',
                nll=nll, score_kind='released_table_component_only',
                full_response_nll=nll if supported else None, omitted_nll_absolute_bound=bound,
                outside_true_count=outside, selected_counts=float(signal.sum()),
                all_constraints_satisfied=None, global_pvalue=None)
