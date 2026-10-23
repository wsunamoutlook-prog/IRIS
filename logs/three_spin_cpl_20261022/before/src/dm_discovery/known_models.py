"""Finite, amplitude-first model benchmarks with explicit on-shell vertices.

These factories encode stated scattering amplitudes, not Lagrangian search,
relic-abundance solvers or full UV completions. Nucleon inputs are fixed and
declared; changing them changes the benchmark.
"""
import numpy as np
from .f_grammar import FCandidate, Exchange
from .scalar_space import ScalarSpace, ScalarExchange
from .spin_one import VectorSpace, VectorExchange
from .physics import MN_GEV
from .lz_recast import GF_GEV_MINUS2, SIN2_THETA_W


def higgsino_transition(*, mass_GeV=1080., delta_keV=350., axial_charges=None):
    """Pure neutral doublet's off-diagonal vector Z current.

    M_21=+i times the real vector-current block; M_12=-i times its inverse.
    The state of lower mass is labelled 1. Nucleon vector coefficients are
    Cn=GF/sqrt(2), Cp=-(1-4sw²)Cn (an overall species phase is conventional).
    Optional (gA^Zp,gA^Zn) are explicit, dimensionless nucleon axial inputs;
    induced-pseudoscalar/finite-q hadronic form factors are NOT supplied.
    None selects only the coherent vector-nucleon subamplitude.
    """
    mz=91.1876; gd=mz*np.sqrt(np.sqrt(2)*GF_GEV_MINUS2)
    cp=-(1-4*SIN2_THETA_W)*gd/2; cn=gd/2
    ap,an=(0.,0.) if axial_charges is None else axial_charges
    return FCandidate(name='Higgsino_Z_transition',species='MajoranaTransition',
        mass_GeV=mass_GeV,delta_keV=delta_keV,
        exchanges=(Exchange(kind='vector',mass_GeV=mz,chi=(gd,0.),
            proton=(cp,gd*ap/2),neutron=(cn,gd*an/2)),))


def portal_benchmarks():
    """Three on-shell scalar-portal controls; independent tests fix conventions.

    scalar: g_SSh=0.1*v (dimension 1), real DM, h pole.
    fermion: g_chichi_h=0.1 (dimension 0), Dirac DM, h pole.
    vector: broken-U(1) radial/Higgs mixing, two scalar poles with opposite
    residues: 2*mX²/vD*sin(alpha)*cos(alpha)*(1/(mh²-t)-1/(mr²-t)).
    This vector sector checks physical polarizations and the mixing correlation;
    it is not kinetically mixed dark-photon absorption.
    """
    m=1000.;v=246.;mh=125.1;gp=.30*MN_GEV/v;gn=.32*MN_GEV/v
    fermion=FCandidate(name='Dirac_scalar_portal',mass_GeV=m,
        exchanges=(Exchange(kind='scalar',mass_GeV=mh,chi=(.1,0.),proton=(gp,0.),neutron=(gn,0.)),))
    scalar=ScalarSpace(name='real_scalar_portal',mass_GeV=m,species='real_elastic',
        coefficient_GeV_minus2=1.,reference_GeV=1.,
        exchanges=(ScalarExchange(kind='scalar_t',mass_GeV=mh,dark=.1*v/(2*m),proton=(gp,0.),neutron=(gn,0.)),))
    gv=2*m*m/5000*np.sin(.02)*np.cos(.02)
    vector=VectorSpace(name='real_vector_mixed_scalar_portal',mass_GeV=m,species='real_elastic',
        coefficient_GeV_minus2=1.,reference_GeV=1.,
        exchanges=tuple(VectorExchange(kind='scalar_t',mass_GeV=M,dark=sign*gv/(2*m),
            proton=(gp,0.),neutron=(gn,0.)) for M,sign in ((mh,1),(500.,-1))))
    return scalar,fermion,vector
