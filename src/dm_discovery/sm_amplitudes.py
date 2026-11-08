"""SM microscopic kernels with explicit external states (GeV, hbar=c=1).

No arbitrary SM Wilson coefficients. Nuclear charge-only approximation excludes
axial/inelastic channels. ENDF probabilities determine a spin-averaged |M|^2,
NOT complex neutron helicity amplitudes; interference/partial waves unavailable.
"""
import numpy as np
from scipy.special import spherical_jn
from .amplitude_space import GAMMA, G5, METRIC
from .atmospheric_neutrino import GF, SIN2W
from .physics import GEV2_CM2, HBARC_GEV_FM
from .neutron_elastic import MN_MEV

VERSION = 'SM-external-state-kernels-1'
ME = .00051099895
ALPHA = 1 / 137.035999084


def helm_amplitude(q, A):
    """Real Helm amplitude, including the signs across diffraction zeros."""
    q = np.asarray(q, float) / HBARC_GEV_FM
    if not np.isfinite(q).all() or np.any(q < 0) or A <= 0:
        raise ValueError('Physical momentum and mass number required')
    c = 1.23 * A**(1/3) - .60
    radius = np.sqrt(c*c + 7*np.pi**2*.52**2/3 - 5*.9**2)
    x = q*radius
    ratio = np.ones_like(x)
    np.divide(3*spherical_jn(1, x), x, out=ratio, where=x != 0)
    return ratio*np.exp(-.5*(q*.9)**2)


def elastic_endpoint(energy, mass):
    energy = np.asarray(energy, float)
    if not np.isfinite(energy).all() or np.any(energy <= 0) or not np.isfinite(mass) or mass <= 0:
        raise ValueError('Positive energy/mass required')
    return 2*energy**2/(mass+2*energy)


def neutrino_vector_amplitude(energy, recoil, mass, weak_charge, form_factor=1.):
    """nu_L + spin-zero charge -> nu_L + same charge; no incoming spin average.

    M = -GF Qw/(2 sqrt(2)) F * [ubar(k') gamma^mu(1-gamma5)u(k)](P+P')_mu.
    Spinors u^dagger u=2E. Target at rest, outgoing neutrino in x-z plane.
    Odd-A Xe uses only this vector charge term, not its full spin response.
    """
    end = elastic_endpoint(energy, mass)
    if not np.isfinite([recoil, weak_charge, form_factor]).all() or not 0 <= recoil <= end:
        raise ValueError('Outside elastic amplitude kinematics')
    ep = energy-recoil
    s2 = mass*recoil/(2*energy*ep)
    # Endpoint has an exact zero amplitude. Avoid sqrt of a rounded negative.
    if recoil == end:return 0j
    if not 0 <= s2 <= 1:raise ArithmeticError('Unresolved neutrino angle')
    si, co = np.sqrt(s2), np.sqrt(1-s2)
    ui = np.sqrt(energy)*np.array([0., 1., 0., -1.], complex)
    uf = np.sqrt(ep)*np.array([-si, co, si, -co], complex)
    k = np.array([energy, 0., 0., energy])
    kp = np.array([ep, 2*ep*si*co, 0., ep*(1-2*s2)])
    current = np.array([uf.conj() @ GAMMA[0] @ g @ (np.eye(4)-G5) @ ui for g in GAMMA])
    target_current = np.array([2*mass, 0., 0., 0.])+k-kp
    return -GF*weak_charge*form_factor/(2*np.sqrt(2))*np.sum(METRIC*current*target_current)


def neutrino_vector_squared(energy, recoil, mass, weak_charge, form_factor=1.):
    """Independent analytic contraction of the same weak currents."""
    end = elastic_endpoint(energy, mass)
    t = np.asarray(recoil, float)
    if not np.isfinite(t).all() or np.any(t < 0):raise ValueError('Nonnegative finite recoil required')
    if not np.isfinite(weak_charge) or not np.isfinite(form_factor).all():raise ValueError('Finite nuclear current required')
    # Exact endpoint factorization; same result for antineutrinos in this term.
    f = np.where(t <= end, (end-t)/end, 0.)
    return 8*GF**2*weak_charge**2*mass**2*energy**2*f*form_factor**2


def neutrino_vector_dsigma(energy, recoil, mass, weak_charge, form_factor=1.):
    """d sigma/dT in GeV^-3, derived with exact two-body phase space."""
    return neutrino_vector_squared(energy, recoil, mass, weak_charge, form_factor)/(32*np.pi*mass*energy**2)


def neutron_squared(evaluation, kinetic_MeV, recoil_keV):
    """Invariant spin-averaged |M|^2 from ENDF, dimensionless.

    d sigma/dt=|M|^2/(16 pi lambda), lambda=4 M^2 K(K+2mn), t=-2MT.
    Includes ENDF's strong-interaction nuclear/angular response, no extra Helm.
    """
    k = kinetic_MeV*1e-3
    mass = evaluation.awr*MN_MEV*1e-3
    ds = evaluation.differential(kinetic_MeV, recoil_keV)*1e-24/GEV2_CM2*1e6
    return 32*np.pi*mass*k*(k+2*MN_MEV*1e-3)*ds


def neutron_dsigma(evaluation, kinetic_MeV, recoil_keV):
    """Reconstruct barns/keV from invariant squared amplitude and phase space."""
    k = kinetic_MeV*1e-3
    mass = evaluation.awr*MN_MEV*1e-3
    return neutron_squared(evaluation, kinetic_MeV, recoil_keV)/(32*np.pi*mass*k*(k+2*MN_MEV*1e-3))*GEV2_CM2/1e-24*1e-6


def compton_kernel(energy, cosine):
    """gamma e(rest) -> gamma e, tree QED, unpolarized; free electron only.

    Returns invariant |M|^2 and d sigma/dOmega [GeV^-2]. Bound electrons,
    photoelectric absorption and material transport are not covered.
    """
    if not np.isfinite([energy, cosine]).all() or energy <= 0 or not -1 <= cosine <= 1:
        raise ValueError('Physical Compton kinematics required')
    r = 1/(1+energy/ME*(1-cosine))
    m2 = 2*(4*np.pi*ALPHA)**2*(r+1/r-(1-cosine**2))
    return dict(amplitude_squared=m2,dsigma_dOmega_GeV_minus2=m2*r*r/(64*np.pi**2*ME**2),
                outgoing_energy_GeV=r*energy, electron_recoil_GeV=energy*(1-r))


def neutrino_electron_kernel(energy, recoil, flavor='e', antiparticle=False):
    """SM low-energy four-fermion limit, free electron target, no atomic binding."""
    if flavor not in ('e','mu','tau') or not isinstance(antiparticle, bool):
        raise ValueError('Explicit SM flavor and particle/antiparticle required')
    end = elastic_endpoint(energy, ME)
    if 2*ME*energy/80.4**2 > .01:
        raise NotImplementedError('Outside the declared low-energy four-fermion domain')
    if not np.isfinite(recoil) or not 0 <= recoil <= end:raise ValueError('Outside nu-e kinematics')
    gl, gr = SIN2W+(.5 if flavor=='e' else -.5), SIN2W
    if antiparticle:gl, gr=gr, gl
    ds = 2*GF**2*ME/np.pi*(gl*gl+gr*gr*(1-recoil/energy)**2-gl*gr*ME*recoil/energy**2)
    if ds < 0:raise ArithmeticError('Negative weak cross section')
    return dict(amplitude_squared=32*np.pi*ME*energy**2*ds,dsigma_dT_GeV_minus3=ds)
