"""Finite splitting coordinates and necessary kinematic/NR validity screens.

These screens do not certify nuclear matching or detector migration. The rate
backend retains its existing NR formulas; unsupported points get no score.
"""
import math

from .physics import C_KMS, XE_NUCLEAR_GEV

DELTA_MIN_KEV = -200_000.0
DELTA_MAX_KEV = 1_000.0
DELTA_SCALE_KEV = 1.0
SPLITTING_VERSION = 'branch-splitting-1'
RECOIL_WINDOW_KEV = (1.0, 700.0)
MAX_SPLITTING_FRACTION = 1e-3
MAX_OUTGOING_SPEED = 0.1


def splitting_search_policy():
    return dict(version=SPLITTING_VERSION, parameter='delta_keV',
        lower_keV=DELTA_MIN_KEV, upper_keV=DELTA_MAX_KEV,
        definition='outgoing minus incoming dark-state rest mass; not recoil energy',
        elastic='fixed zero, separate discrete control',
        endothermic=dict(scale='endo_fraction', coordinate='(delta-lower)/(min(upper, Xe halo threshold at trial mass)-lower)',
                         optimizer_bounds=[0., 1.], proposal_bounds_unit='keV'),
        exothermic=dict(scale='asinh', coordinate='asinh(delta_keV / 1 keV)',
                       transition_scale_keV=DELTA_SCALE_KEV, positive_minimum_splitting=None),
        branch_budget='Agent selects a branch; no quota implied by coordinate interval length',
        nr_screen=dict(max_splitting_fraction=MAX_SPLITTING_FRACTION,
                       max_outgoing_speed_c=MAX_OUTGOING_SPEED,
                       meaning='Conservative necessary expansion screens, not truncation-error bounds'),
        scope='Frozen halo and 1..700 keV true-recoil support; no extrapolated response or lifetime')


def _incoming(mass, speed):
    if not math.isfinite(mass) or mass <= 0 or not 0 <= speed < 1:
        raise ValueError('Positive mass and subluminal finite speed required')
    root=math.sqrt(1-speed*speed)
    kinetic=mass*speed*speed/(root*(1+root))
    return mass+kinetic, (mass+kinetic)*speed, kinetic


def endothermic_limit_keV(mass, halo):
    """Exact sqrt(s)-m-M endpoint, rationalized for heavy incoming masses."""
    _, _, kinetic=_incoming(mass, (halo.vesc_kms+halo.vlab_kms)/C_KMS)
    limits=[]
    for target in XE_NUCLEAR_GEV:
        total=mass+float(target); ds=2*float(target)*kinetic
        limits.append(ds/(math.sqrt(total*total+ds)+total)*1e6)
    return min(DELTA_MAX_KEV, max(limits))


def interval_at_mass(coordinate, mass, halo):
    lower=coordinate.lower
    upper=min(coordinate.upper, endothermic_limit_keV(mass, halo))
    if upper <= lower:
        raise ValueError('Declared endothermic interval is closed at this trial mass')
    return lower, upper


def splitting_at_recoil(mass, target, recoil_keV, speed, cosine):
    """Outgoing minus incoming mass (keV); masses GeV, speed in c, cosine unitless."""
    if target <= 0 or recoil_keV < 0 or not -1 <= cosine <= 1:
        raise ValueError('Invalid target, recoil or angle')
    energy, momentum, _=_incoming(mass, speed)
    recoil=recoil_keV*1e-6
    transfer=math.sqrt(recoil*(recoil+2*target))
    change=-2*(energy+target)*recoil+2*momentum*transfer*cosine
    radicand=mass*mass+change
    if radicand <= 0 or energy <= recoil:
        raise ValueError('No positive outgoing mass/energy at this recoil and angle')
    return change/(math.sqrt(radicand)+mass)*1e6


def recoil_support_keV(mass, delta_keV, target, speed):
    """Exact lab recoil endpoints at speed, using CM scattering angles +/-1.

    The union over 0..speed fills this interval: lower kinetic energy cannot
    enlarge it. A closed channel returns None; no negative radicand is clipped.
    """
    outgoing=mass+delta_keV*1e-6
    if outgoing <= 0 or target <= 0:
        raise ValueError('Positive outgoing/target mass required')
    energy, p, kinetic=_incoming(mass, speed)
    total=mass+target; ds=2*target*kinetic
    root_s=math.sqrt(total*total+ds)
    delta=delta_keV*1e-6
    a=ds-delta*(2*total+delta)
    if a < 0:
        return None
    b=4*mass*target+ds-2*(mass-target)*delta-delta*delta
    if b < 0:
        raise ArithmeticError('Unresolved two-body phase space')
    pcm=math.sqrt(a*b)/(2*root_s)
    target_cm=math.hypot(target, pcm)
    gamma=(energy+target)/root_s
    beta=p/(energy+target)
    # Boost momenta then use p^2/(E+M), avoiding cancellation at low recoil.
    endpoints=[]
    for sign in (-1, 1):
        z=gamma*(sign*pcm+beta*target_cm)
        er=z*z/(math.hypot(target,z)+target)
        endpoints.append(er*1e6)
    return min(endpoints), max(endpoints)


def kinematic_screen(card):
    """Necessary checks before the existing leading-NR/nuclear scoring path."""
    mass=card.mass_GeV; delta=card.delta_keV; outgoing=mass+delta*1e-6
    speed=(card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS
    _, _, kinetic_in=_incoming(mass, speed)
    overlaps=[]
    for target in XE_NUCLEAR_GEV:
        support=recoil_support_keV(mass,delta,float(target),speed)
        if support is None:
            continue
        low=max(RECOIL_WINDOW_KEV[0],support[0]); high=min(RECOIL_WINDOW_KEV[1],support[1])
        if low < high:
            overlaps.append(dict(target_mass_GeV=float(target),lower_keV=low,upper_keV=high))
    base=dict(version=SPLITTING_VERSION, delta_keV=delta, incoming_mass_GeV=mass,
              outgoing_mass_GeV=outgoing, halo_max_kms=speed*C_KMS,
              response_window_keV=list(RECOIL_WINDOW_KEV), isotope_overlaps=overlaps,
              physical_exclusion=False, full_NR_certificate=False)
    if not overlaps:
        return dict(base,status='unsupported_physics',code='no_kinematic_support_in_response_window',
                    reason='No exact recoil support inside the frozen 1..700 keV response; outside-window migration is not modeled')
    fraction=abs(delta)*1e-6/min(mass,outgoing)
    # A conservative bound on final speed for all incident speeds and all
    # recoils in the overlap: final E <= E_in(vmax)-lowest possible recoil.
    kinetic_out=kinetic_in-delta*1e-6-min(r['lower_keV'] for r in overlaps)*1e-6
    if kinetic_out < 0:
        raise ArithmeticError('Inconsistent outgoing kinetic-energy bound')
    speed_out=math.sqrt(kinetic_out*(kinetic_out+2*outgoing))/(outgoing+kinetic_out)
    base.update(splitting_fraction=fraction,outgoing_speed_upper_c=speed_out,
                thresholds=dict(splitting_fraction=MAX_SPLITTING_FRACTION,outgoing_speed_c=MAX_OUTGOING_SPEED))
    if fraction > MAX_SPLITTING_FRACTION or speed_out > MAX_OUTGOING_SPEED:
        return dict(base,status='unsupported_physics',code='outside_leading_NR_expansion_screen',
                    reason='Large mass splitting or outgoing speed requires extended matching/rate validation; not a physical exclusion')
    return dict(base,status='passed_necessary_screen',code='existing_matching_and_unitarity_still_required')
