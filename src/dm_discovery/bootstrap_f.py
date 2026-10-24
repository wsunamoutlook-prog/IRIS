"""Finite correlated F construction, not a complete S-matrix bootstrap.

Two distinguishable Dirac dark states, point proton/neutron; metric +---.
All coefficients below define on-shell amplitudes. No Lagrangian is compiled.
The 714 redundant contact generators span the declared Lorentz-contraction
ansatz through two explicit derivatives; no minimal SCT quotient is claimed.
F=R h is a coordinate conversion, not sixteen independently fitted functions.
Only scalar t-channel poles and the stated X/Y self-energy order are included.
"""
from functools import lru_cache
from fractions import Fraction
from typing import Literal
import numpy as np
from pydantic import Field, model_validator
from .schemas import Strict, digest
from .amplitude_space import (ContactTerm, contact_generators, regular_term,
                              chart, project_f)
from .amplitude_extensions import TransitionPoint
from .amplitude_numerics import coherent_sum, t_denominator, NumericalAmplitudeError
from .f_loops import ScalarPairSelfEnergy

VERSION = 'correlated-dirac-f-1'


class HermitianTwoState(Strict):
    """H[out,in]; four independent real coordinates, dimensionless."""
    diagonal_1: float = 0.
    diagonal_2: float = 0.
    transition_real: float = 0.
    transition_imag: float = 0.

    def array(self):
        z = complex(self.transition_real, self.transition_imag)
        return np.array([[self.diagonal_1, z.conjugate()],
                         [z, self.diagonal_2]], complex)


class CoupledContact(Strict):
    tensor: ContactTerm
    proton: HermitianTwoState = HermitianTwoState()
    neutron: HermitianTwoState = HermitianTwoState()

    @model_validator(mode='after')
    def unique_normalization(self):
        if self.tensor.h != 1.:
            raise ValueError('Use the species matrices for coefficients; tensor.h must be 1')
        return self


class PairCut(Strict):
    """Declared distinct real X,Y, including equal-mass distinct species."""
    mass_x_GeV: float = Field(gt=0)
    mass_y_GeV: float = Field(gt=0)
    kappa_GeV: float = Field(ge=0)
    subtraction: Literal['Pi(0)=Pi_prime(0)=0'] = 'Pi(0)=Pi_prime(0)=0'


class BootstrapPairSelfEnergy(ScalarPairSelfEnergy):
    """Stable exact-threshold specialization; legacy nonthreshold formula retained.

    At z=(mx+my)^2, A-z*x*(1-x)=((mx+my)*x-my)^2. Integrate the
    logarithmic singularity analytically instead of subtracting r from 1.
    This does not regularize a physical mediator pole or change Im Pi.
    """
    def self_energy(self,z):
        if z != self.threshold:
            return super().self_energy(z)
        from scipy.integrate import quad
        mx,my=self.intermediate_GeV,self.second_intermediate_GeV
        scale=mx+my; a=mx/scale; b=my/scale
        # Divide A by scale^2 inside the logarithm: the expression is dimensionless.
        def smooth(x):
            A=a*a*x+b*b*(1-x)
            return np.log(A)-x*(1-x)/A
        value,error,*message=quad(smooth,0.,1.,epsabs=1e-12,epsrel=2e-10,limit=200,full_output=1)
        # quad(full_output=1) returns an info dict before a possible failure message.
        if len(message)>1 or not np.isfinite([value,error]).all() or error>max(1e-12,2e-10*abs(value)):
            raise ArithmeticError('Threshold scalar-pair integral unresolved')
        logarithm=2*(b*np.log(b)+a*np.log(a)-1)
        return complex(self.kappa_GeV**2/(16*np.pi**2)*(value-logarithm))


class FactorizedScalar(Strict):
    """g_X^chi[out,in] g_Y^N/(M^2-t); rank-one S/P residue per channel.

    M is a zero-momentum subtraction mass when the self-energy is present.
    Couplings are not inferred from a desired 2x2 residue after the fact.
    """
    mass_GeV: float = Field(gt=0)
    dark_scalar: HermitianTwoState = HermitianTwoState()
    dark_pseudo: HermitianTwoState = HermitianTwoState()
    proton_scalar: float = 0.
    proton_pseudo: float = 0.
    neutron_scalar: float = 0.
    neutron_pseudo: float = 0.
    pair_cut: PairCut | None = None

    def residue(self, nucleon, incoming, outgoing):
        _labels(nucleon, incoming, outgoing)
        return np.outer([self.dark_scalar.array()[outgoing, incoming],
                         self.dark_pseudo.array()[outgoing, incoming]],
                        [getattr(self, nucleon+'_scalar'), getattr(self, nucleon+'_pseudo')])

    def loop(self):
        if self.pair_cut is None:
            return None
        c = self.pair_cut
        return BootstrapPairSelfEnergy(mediator_GeV=self.mass_GeV,
            intermediate_GeV=c.mass_x_GeV, second_intermediate_GeV=c.mass_y_GeV,
            kappa_GeV=c.kappa_GeV)

    def propagator(self, t, tree=False):
        d = t_denominator(self.mass_GeV, t)
        if tree or self.pair_cut is None:
            return 1/d
        return self.loop().coefficients(t)['total']


def _labels(nucleon, incoming, outgoing):
    if nucleon not in ('proton', 'neutron') or incoming not in (0, 1) or outgoing not in (0, 1):
        raise ValueError('N must be proton/neutron and state indices must be 0/1')


@lru_cache(maxsize=1)
def contact_inventory():
    return tuple(contact_generators())


class CorrelatedF(Strict):
    version: Literal['correlated-dirac-f-1'] = VERSION
    species: Literal['two_distinguishable_Dirac_states'] = 'two_distinguishable_Dirac_states'
    masses_GeV: tuple[float, float]
    target_mass_GeV: float = Field(default=.93891875434, gt=0)
    reference_GeV: float = Field(default=1., gt=0)
    contacts: tuple[CoupledContact, ...] = Field(default=(), max_length=714)
    poles: tuple[FactorizedScalar, ...] = Field(default=(), max_length=8)

    @model_validator(mode='after')
    def finite_problem(self):
        if any(not np.isfinite(m) or m <= 0 for m in self.masses_GeV):
            raise ValueError('Two finite positive dark masses are required')
        keys = [digest(c.tensor.model_dump(mode='json')) for c in self.contacts]
        if len(set(keys)) != len(keys):
            raise ValueError('Combine duplicate contact tensors into one species matrix')
        return self

    @property
    def construction_hash(self):
        return digest(self.model_dump(mode='json'))

    def point(self, w, z, incoming=0, outgoing=0):
        _labels('proton', incoming, outgoing)
        return TransitionPoint(m_chi=self.masses_GeV[incoming],
            m_chi_out=self.masses_GeV[outgoing], m_target=self.target_mass_GeV,
            sqrt_s=w, cos_theta=z)

    def _check_point(self, point, incoming, outgoing):
        # Also accept arbitrary on-shell frames for independent covariance tests.
        expected = (self.masses_GeV[incoming], self.masses_GeV[outgoing], self.target_mass_GeV)
        actual = (point.m_chi, getattr(point, 'm_chi_out', point.m_chi), point.m_target)
        if actual != expected:
            raise ValueError('Kinematic masses differ from the declared species channel')

    @lru_cache(maxsize=256)
    def _pole_groups(self,nucleon,incoming,outgoing,tree):
        """Combine exactly equal propagators before testing for a physical pole.

        Products/sums are exact rationals for stored binary64 vertex parameters.
        A genuine nonzero residue must not disappear through float cancellation.
        Different masses or different self-energies are never merged.
        """
        groups={}
        for pole in self.poles:
            key=(pole.mass_GeV, None if tree or pole.pair_cut is None else pole.pair_cut)
            if key not in groups:
                groups[key]=(pole,[[[Fraction(0),Fraction(0)] for _ in range(2)] for _ in range(2)])
            _,residue=groups[key]
            for a,dark in enumerate((pole.dark_scalar,pole.dark_pseudo)):
                z=dark.array()[outgoing,incoming]
                for b,suffix in enumerate(('scalar','pseudo')):
                    g=Fraction(getattr(pole,nucleon+'_'+suffix))
                    residue[a][b][0]+=Fraction(z.real)*g
                    residue[a][b][1]+=Fraction(z.imag)*g
        result=[]
        for pole,residue in groups.values():
            if all(x==0 for row in residue for value in row for x in value):
                continue  # Algebraic zero, no propagator evaluation and no physical pole.
            array=np.zeros((2,2),complex)
            for a in range(2):
                for b in range(2):
                    real,imag=residue[a][b];r,i=float(real),float(imag)
                    if (real!=0 and r==0) or (imag!=0 and i==0) or not np.isfinite([r,i]).all():
                        raise NumericalAmplitudeError('Nonzero exact pole residue is outside binary64 range')
                    array[a,b]=complex(r,i)
            array.flags.writeable=False
            result.append((pole,array))
        return tuple(result)

    def pieces(self, point, nucleon='proton', incoming=0, outgoing=0, tree=False):
        """Yield scalar weight times regular tensor, before chart conversion."""
        _labels(nucleon, incoming, outgoing)
        self._check_point(point, incoming, outgoing)
        ref = self.reference_GeV
        for c in self.contacts:
            t = c.tensor
            h = getattr(c, nucleon).array()[outgoing, incoming]
            weight = (h/ref**(2+len(t.momenta)) * (point.s/ref**2)**t.s_power
                      * (point.t/ref**2)**t.t_power)
            if weight != 0:
                yield weight, t
        for pole,residue in self._pole_groups(nucleon,incoming,outgoing,tree):
            # Declared resonance/perturbative-domain checks precede evaluation.
            propagator = pole.propagator(point.t, tree=tree)
            for a, left in enumerate(('S', 'P')):
                for b, right in enumerate(('S', 'P')):
                    if residue[a, b] != 0:
                        yield residue[a, b]*propagator, ContactTerm(left=left, right=right)

    def matrix(self, point, nucleon='proton', incoming=0, outgoing=0, tree=False):
        parts = [w*regular_term(t, point)
                 for w, t in self.pieces(point, nucleon, incoming, outgoing, tree)]
        return coherent_sum(parts, (4, 4))

    def f_vector(self, point, nucleon='proton', incoming=0, outgoing=0, tree=False):
        """R_a,alpha(s,t;m) times correlated weights, at one nonsingular point.

        R is obtained by the full-spin change of coordinates, not by fitting
        samples of F. This is not a symbolic rational completeness certificate.
        Singular coordinates return F=None; matrix() remains the physical route.
        """
        pieces = list(self.pieces(point, nucleon, incoming, outgoing, tree))
        regular = coherent_sum([w*regular_term(t, point) for w,t in pieces], (4, 4))
        coefficients = np.zeros(16, complex)
        for w,t in pieces:
            converted = project_f(regular_term(t, point), point)
            if converted['F'] is None:
                return dict(status=converted['status'], F=None,
                    condition=converted['condition'], relative_error=None,
                    stable_matrix_available=True)
            coefficients += w*converted['F']
        error = float(np.linalg.norm((chart(point)@coefficients).reshape(4,4)-regular)
                      / max(np.linalg.norm(regular), 1e-300))
        if not np.isfinite(error) or error > 2e-8:
            raise ArithmeticError('Correlated F chart reconstruction unresolved; use regular coordinates')
        return dict(status='ok', F=coefficients, relative_error=error,
                    stable_matrix_available=True)

    def scope(self):
        return dict(version=VERSION, species=self.species, generic_directions=16,
            contact_derivative_grade=2, raw_generators=len(contact_inventory()),
            minimal_independent_contact_basis=False, arbitrary_F=False,
            local_coordinates='Hermitian species matrices on declared Lorentz contractions',
            coordinate_denominators='only inverse generic spin-chart determinant; not physical poles',
            physical_poles='declared scalar t exchange, factorized S/P residues',
            cuts='declared distinct scalar pair self-energy at order g_chi*g_N*kappa^2',
            full_loop=False, full_s_matrix_certificate=False,
            imposed_P_C_CP=False, antiparticle_crossing_validated=False,
            nuclear_matching_integrated=False, data_scoring_integrated=False)
