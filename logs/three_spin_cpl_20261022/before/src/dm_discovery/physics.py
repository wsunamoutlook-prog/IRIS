"""Coherent one-body Helm approximation, NOT LZ's shell-model backend.

c_i^p,n have units GeV^-2; M_rel = 4 m_chi m_N sum_i c_i O_i.
Only O1, O11 and their zero spin-averaged cross term are implemented.
O1 transitions use a constant off-diagonal amplitude + leading NR phase space.
"""
import numpy as np
from scipy.special import erf, erfc, exprel, spherical_jn
from .schemas import Halo, ModelSpec

C_KMS = 299792.458
C_CMS = C_KMS * 1e5
GEV_KG = 1.7826619216279e-27
GEV2_CM2 = 0.3893793721e-27
KEV_GEV = 1e-6
DAY_SECONDS = 86400.0
HBARC_GEV_FM = 0.1973269804
AMU_GEV = 0.93149410242
ME_GEV = 0.00051099895
MN_GEV = 0.93891875434  # average p/n normalization, fixed convention
_HALO_NODES, _HALO_WEIGHTS = np.polynomial.legendre.leggauss(16)

# NIST measured ATOMIC masses, atom fractions. Nuclear masses below subtract
# Z electron rest masses; atomic binding energy (< 0.02 MeV) is neglected.
XE_A = np.array([124, 126, 128, 129, 130, 131, 132, 134, 136])
XE_ATOMIC_U = np.array([123.9058920,125.9042983,127.9035310,128.9047808611,
                       129.903509349,130.90508406,131.9041550856,133.90539466,135.907214484])
XE_ATOM_FRACTIONS = np.array([.000952,.000890,.019102,.264006,.040710,.212324,.269086,.104357,.088573])
XE_NUCLEAR_GEV = XE_ATOMIC_U * AMU_GEV - 54 * ME_GEV
XE_MASS_FRACTIONS = XE_ATOM_FRACTIONS * XE_ATOMIC_U / np.dot(XE_ATOM_FRACTIONS, XE_ATOMIC_U)


class PhysicsError(ValueError):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def reduced_mass(mchi, ma):
    return mchi * ma / (mchi + ma)


def vmin(energy_keV, mchi, ma, delta_keV=0.0):
    e = np.asarray(energy_keV, dtype=float) * KEV_GEV
    if np.any(e <= 0) or mchi <= 0 or np.any(np.asarray(ma) <= 0):
        raise ValueError("Positive recoil energies and masses required")
    return np.abs(ma * e / reduced_mass(mchi, ma) + delta_keV * KEV_GEV) / np.sqrt(2 * ma * e)


def recoil_endpoints(mchi, ma, speed, delta_keV):
    mu = reduced_mass(mchi, ma)
    if speed <= 0:
        raise ValueError("Positive speed required")
    rad = 1 - 2 * delta_keV * KEV_GEV / (mu * speed**2)
    if rad < 0:
        return None
    a = mu**2 * speed**2 / (2 * ma) / KEV_GEV
    return a * (1 - np.sqrt(rad))**2, a * (1 + np.sqrt(rad))**2


def vperp_inelastic(v, q, mu, delta_GeV):
    """q = target outgoing minus incoming; v = incoming chi minus target.
    Energy conservation: v.q = q²/(2mu)+delta; hence this vector is transverse.
    """
    v, q = np.asarray(v), np.asarray(q)
    return v - q / (2 * mu) - delta_GeV * q / np.dot(q, q)


def halo_norm(h):
    z = h.vesc_kms / h.v0_kms
    if z < .1:
        # 4/sqrt(pi) int_0^z t^2 exp(-t^2) dt. The direct erf subtraction
        # loses its leading O(z) terms, leaving an inaccurate O(z^3) result.
        from math import factorial
        return 4*z**3/np.sqrt(np.pi)*sum((-z*z)**n/(factorial(n)*(2*n+3)) for n in range(8))
    return erf(z) - 2 / np.sqrt(np.pi) * z * np.exp(-z*z)


def eta(vmin_c, h=Halo()):
    """Mean inverse dimensionless speed, normalized truncated Maxwellian.

    Near coincident erf arguments and the escape boundary, integrate the
    analytically subtracted exponential on a finite interval. A fixed
    16-point Gauss rule is used only on smooth, short intervals; this avoids
    turning cancellation error into a zero rate. Other points use erfc for
    same-sign positive arguments, preserving the exponentially small tails.
    """
    v = np.asarray(vmin_c, dtype=float)
    if np.any(~np.isfinite(v)) or np.any(v < 0):
        raise ValueError("Finite nonnegative minimum speeds required")
    x = v * C_KMS / h.v0_kms
    y, z = h.vlab_kms / h.v0_kms, h.vesc_kms / h.v0_kms
    a = h.v0_kms / C_KMS
    norm = halo_norm(h)
    result = np.zeros_like(x)
    low = x-z < -y
    if np.any(low):
        xl = x[low]
        if y < .01 or z < .1:
            t = xl[:, None] + y*_HALO_NODES
            d2 = (z-np.abs(t))*(z+np.abs(t))
            integrand = np.exp(-t*t)*(-np.expm1(-d2))
            result[low] = (integrand@_HALO_WEIGHTS)/(np.sqrt(np.pi)*a*norm)
        else:
            lower, upper = xl-y, xl+y
            difference = np.where(lower >= 0, erfc(lower)-erfc(upper), erf(upper)-erf(lower))
            result[low] = (difference-4/np.sqrt(np.pi)*y*np.exp(-z*z))/(2*y*a*norm)
    high = (~low) & (x-z < y)
    if np.any(high):
        xh = x[high]
        # (z-x)+y retains the O(y) interval when x==z and y << eps*z.
        width = (z-xh)+y
        use_quadrature = (width*np.maximum(z, width) <= 1) | (y < .01) | (z < .1)
        high_result = np.empty_like(xh)
        if np.any(use_quadrature):
            delta = width[use_quadrature, None]*(1-_HALO_NODES)/2
            t = z-delta
            # z^2-t^2 in factored form remains accurate arbitrarily near z.
            d2 = delta*(2*z-delta)
            integral = (np.exp(-t*t)*(-np.expm1(-d2)))@_HALO_WEIGHTS
            high_result[use_quadrature] = (width[use_quadrature]/y)*integral/(2*np.sqrt(np.pi)*a*norm)
        if np.any(~use_quadrature):
            lower = xh[~use_quadrature]-y
            difference = np.where(lower >= 0, erfc(lower)-erfc(z), erf(z)-erf(lower))
            high_result[~use_quadrature] = (difference-2/np.sqrt(np.pi)*width[~use_quadrature]*np.exp(-z*z))/(2*y*a*norm)
        result[high] = high_result
    if np.any(~np.isfinite(result)) or np.any(result < 0):
        raise PhysicsError("numerical_failure", "Nonfinite or negative SHM mean inverse speed")
    return result


def speed_pdf(v_c, h=Halo()):
    v = np.asarray(v_c, dtype=float)
    if np.any(~np.isfinite(v)):
        raise ValueError("Finite speeds required")
    x = v*C_KMS/h.v0_kms
    a, y, z = h.v0_kms/C_KMS, h.vlab_kms/h.v0_kms, h.vesc_kms/h.v0_kms
    denominator = np.sqrt(np.pi)*a*halo_norm(h)
    result = np.zeros_like(x)
    low = (x >= 0) & (x-z < -y)
    xl = x[low]
    # exprel(-4xy) = (1-exp(-4xy))/(4xy), with its exact finite limit 1.
    result[low] = 4*xl*xl*np.exp(-(xl-y)**2)*exprel(-4*xl*y)/denominator
    high = (x-z >= -y) & (x-z < y)
    xh = x[high]
    width = (z-xh)+y
    factor = z+xh-y
    d2 = width*factor
    result[high] = xh*np.exp(-(xh-y)**2)*(width/y)*factor*exprel(-d2)/denominator
    if np.any(~np.isfinite(result)) or np.any(result < 0):
        raise PhysicsError("numerical_failure", "Nonfinite or negative SHM speed density")
    return result


def helm_squared(q_GeV, A):
    q = np.asarray(q_GeV) / HBARC_GEV_FM
    s, a = .9, .52
    c = 1.23 * np.asarray(A)**(1/3) - .60
    rn = np.sqrt(c*c + 7*np.pi**2*a*a/3 - 5*s*s)
    x = q * rn
    ratio = np.ones_like(x, dtype=float)
    np.divide(3*spherical_jn(1, x), x, out=ratio, where=x != 0)
    return ratio**2 * np.exp(-(q*s)**2)


def validate_physics(m: ModelSpec):
    ops = {t.operator for t in m.terms}
    if m.model_level in ("UV_complete", "simplified_model"):
        raise PhysicsError("invalid_theory", "No gauge mediator or UV consistency backend")
    if m.dm_nature != "Dirac":
        raise PhysicsError("unsupported_matching", "Majorana rate normalization not validated")
    archive = m.applicability == "archived_one_body_elastic_low_energy"
    relmap = {"SS":"O1", "VV":"O1", "AA":"O4", "SP":"O10", "PS":"O11", "PP":"O6"}
    if m.model_level == "relativistic_EFT":
        if not ops <= relmap.keys() or m.splitting_keV != 0:
            raise PhysicsError("unsupported_matching", "Only declared elastic nucleon bilinear templates supported")
        # SS/VV cancellation suppresses the retained leading order and exposes
        # omitted terms. Refuse rather than report an identically zero theory.
        if {"SS", "VV"} <= ops:
            raise PhysicsError("unsupported_matching", "SS+VV requires subleading matching near cancellations")
        rate_ops = {relmap[o] for o in ops}
    else:
        rate_ops = ops
    if archive:
        if not rate_ops <= {"O1", "O4", "O6", "O10", "O11"} or m.splitting_keV != 0:
            raise PhysicsError("unsupported_matching", "Archived response supports only elastic O1/O4/O6/O10/O11")
    elif not rate_ops <= {"O1", "O11"}:
        raise PhysicsError("unsupported_matching", "Spin response requires explicit archived backend applicability")
    if m.splitting_keV != 0 and ops != {"O1"}:
        raise PhysicsError("unsupported_matching", "Only constant-amplitude O1 transitions validated")
    if abs(m.splitting_keV)*KEV_GEV/m.mass_GeV > 1e-3:
        raise PhysicsError("outside_validity", "Splitting exceeds leading-NR validity")


def coherent_squared(m, q2, A):
    result = np.zeros_like(q2)
    for t in m.terms:
        ca = 54*t.proton + (A-54)*t.neutron
        if t.operator == "O1":
            result = result + ca**2
        elif t.operator == "O11":
            result = result + ca**2*q2/(4*MN_GEV**2)
        else:
            raise PhysicsError("unsupported_matching", "Rate requires compiled O1/O11")
    # O1/O11 interference = Tr(S_chi) = 0. p/n interference is inside ca².
    return result


def recoil_rate(energy_keV, m: ModelSpec, form_factor=True):
    """events / kg / day / keV_nr. All velocity kinematics use v/c."""
    validate_physics(m)
    if m.applicability != "ground_state_nuclei_one_body_coherent_Helm":
        raise PhysicsError("unsupported_matching", "Archived model cannot use Helm backend")
    e = np.atleast_1d(energy_keV).astype(float)
    if np.any(~np.isfinite(e)) or np.any(e <= 0):
        raise ValueError("Finite positive recoil grid required")
    ma = XE_NUCLEAR_GEV[:, None]
    q2 = 2*ma*e[None, :]*KEV_GEV
    if np.sqrt(q2).max() > min(m.q_max_GeV, .1*m.cutoff_GeV, .1*m.mass_GeV):
        raise PhysicsError("outside_validity", "Grid exceeds q-domain/contact/NR expansion guard")
    # Targets per kg uses atomic mass (detector includes electrons).
    nt = XE_MASS_FRACTIONS[:, None] / (XE_ATOMIC_U[:, None]*AMU_GEV*GEV_KG)
    dsigma_pref = ma/(2*np.pi)*coherent_squared(m, q2, XE_A[:, None])
    ff = helm_squared(np.sqrt(q2), XE_A[:, None]) if form_factor else 1.0
    integral = eta(vmin(e[None, :], m.mass_GeV, ma, m.splitting_keV), m.halo)
    result = (m.halo.rho_GeV_cm3/m.mass_GeV*m.initial_state_fraction*C_CMS*DAY_SECONDS
              * GEV2_CM2*KEV_GEV*np.sum(nt*dsigma_pref*ff*integral, axis=0))
    if np.any(~np.isfinite(result)) or np.any(result < 0):
        raise PhysicsError("numerical_failure", "Nonfinite or negative rate")
    return result
