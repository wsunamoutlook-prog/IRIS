"""Bounded vector benchmark and actual released gamma-ray likelihood inputs.

No arbitrary nucleon amplitude is crossed into quarks. One explicitly shared
Dirac/vector/quark card supplies both processes. This is a simplified-model
benchmark, not an anomaly-free UV completion, relic prediction, or CMS recast.
"""
import csv
import hashlib
import io
from pathlib import Path
import tarfile
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
from pydantic import Field, model_validator
from scipy.interpolate import RegularGridInterpolator
from scipy.optimize import minimize_scalar
from .schemas import Strict
from .amplitude_space import ContactTerm, regular_term, project_f

VERSION = "cross-scale-vector-fermi-sed-1"
GEV2_TO_CM2 = 0.3893793721e-27
C_CM_S = 2.99792458e10
# Fixed benchmark masses, GeV; tree kinematics, not running Yukawa masses.
QUARK_MASSES = dict(u=.0022, d=.0047, s=.096, c=1.27, b=4.18, t=172.76)
PINNED = {
    "dSphs.tar.gz": "17d4cd231175696304fe7df2dd1749bbaa897c137eb842df9660521ee60d4e16",
    "dSphs.csv": "0e98f78105069a047b8b99b43960048089450b8451f31b112334cdf0650bb1cb",
    "PPPC_AtProduction_gammas.zip": "5adff547fd16ae3cefa55fc37f3d62f0adc37e317a9297ec374708429fac601a",
    "cms_exo_20_004.info": "79f2f05a6dd8a58b1f57b624c70b1d1d23ed0acbb07373a5fffd8c0a3abe008b",
}


class UnsupportedInput(ValueError):
    """Missing/out-of-domain input; must never be interpreted as exclusion/pass."""


def checked_file(directory, name):
    raw = (Path(directory)/name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINNED[name]:
        raise UnsupportedInput(f"Hash mismatch: {name}")
    return raw


class VectorBenchmark(Strict):
    m_chi_GeV: float = Field(ge=200, le=10000)
    mediator_GeV: float = Field(gt=0)
    g_chi: float = Field(ge=-1, le=1)
    g_quark: float = Field(ge=-1, le=1)  # common vector coupling to six flavours

    @model_validator(mode="after")
    def domain(self):
        if self.mediator_GeV <= self.m_chi_GeV:
            raise ValueError("This benchmark omits the open mediator-pair final state")
        if abs(self.mediator_GeV**2-4*self.m_chi_GeV**2) < .2*self.mediator_GeV**2:
            raise ValueError("Near-resonance region needs a separate width/resummation treatment")
        if self.width()/self.mediator_GeV > .1:
            raise ValueError("Broad mediators are outside the benchmark domain")
        return self

    def width(self):
        def partial(mass, coupling, colors):
            r = (mass/self.mediator_GeV)**2
            return (colors*coupling**2*self.mediator_GeV/(12*np.pi)*(1+2*r)*np.sqrt(1-4*r)
                    if r < .25 else 0.)
        return partial(self.m_chi_GeV, self.g_chi, 1) + sum(
            partial(m, self.g_quark, 3) for m in QUARK_MASSES.values())

    def nucleon_c1(self):
        """LO conserved vector charge, q^2=0, p=n for universal quark coupling."""
        c = 3*self.g_chi*self.g_quark/self.mediator_GeV**2
        return dict(proton=c, neutron=c)

    def sigma_p_cm2(self):
        mn = .9382720813
        mu = mn*self.m_chi_GeV/(mn+self.m_chi_GeV)
        return mu**2*self.nucleon_c1()["proton"]**2/np.pi*GEV2_TO_CM2

    def quark_matrix(self, point):
        if point.m_chi != self.m_chi_GeV:
            raise ValueError("External DM mass differs from the shared card")
        # Equal-mass diagonal vector currents conserved: longitudinal term vanishes.
        c = self.g_chi*self.g_quark/(self.mediator_GeV**2-point.t)
        return c*regular_term(ContactTerm(left="V", right="V", pairs=((0, 1),)), point)

    def quark_f(self, point):
        return project_f(self.quark_matrix(point), point)

    def sigma_v_by_flavour(self):
        """chi anti-chi -> q anti-q, v_rel -> 0, cm^3/s (Dirac pair definition).

        Pure vector tree numerator, fixed narrow total width in timelike
        denominator, no width in spacelike scattering. No Sommerfeld correction.
        """
        m, M = self.m_chi_GeV, self.mediator_GeV
        den = (M*M-4*m*m)**2 + (M*self.width())**2
        return {q: 3*self.g_chi**2*self.g_quark**2/(2*np.pi) *
                (2*m*m+mq*mq)*np.sqrt(1-mq*mq/(m*m))/den*GEV2_TO_CM2*C_CM_S
                for q, mq in QUARK_MASSES.items()}


class PhotonYields:
    """PPPC Release 6 EW-corrected dN/dlog10x, linear in mass and log10x.

    No extrapolation. This initial adapter admits continuum quark channels only;
    line distributions and other channels require their own response treatment.
    """
    def __init__(self, directory):
        with zipfile.ZipFile(io.BytesIO(checked_file(directory, "PPPC_AtProduction_gammas.zip"))) as z:
            text = z.read("AtProduction_gammas.dat").decode("ascii")
        header = text.splitlines()[0].split()
        data = np.loadtxt(io.StringIO(text), skiprows=1)
        self.masses = np.unique(data[:, 0]); self.logx = np.unique(data[:, 1])
        expected = np.array([(m, x) for m in self.masses for x in self.logx])
        if data.shape[0] != len(expected) or not np.array_equal(data[:, :2], expected):
            raise UnsupportedInput("PPPC grid is not the declared rectangular ordered grid")
        self.values = {q: data[:, header.index(q)].reshape(len(self.masses), len(self.logx))
                       for q in ("q", "c", "b", "t")}
        if any(not np.isfinite(v).all() or np.any(v < 0) for v in self.values.values()):
            raise UnsupportedInput("Invalid PPPC yields")
        self.interpolators = {q: RegularGridInterpolator((self.masses, self.logx), v)
                              for q, v in self.values.items()}

    def dnde(self, mass, energies_GeV, channel):
        e = np.asarray(energies_GeV, float)
        if channel not in self.interpolators or not np.isfinite(mass) or not self.masses[0] <= mass <= self.masses[-1]:
            raise UnsupportedInput("Unsupported PPPC mass/channel")
        if not np.isfinite(e).all() or np.any(e <= 0):
            raise UnsupportedInput("Positive finite energies required")
        result = np.zeros_like(e)
        inside = e <= mass
        lx = np.log10(e[inside]/mass)
        if np.any(lx < self.logx[0]):
            raise UnsupportedInput("Photon energy below tabulated PPPC x domain")
        result[inside] = self.interpolators[channel](np.column_stack((np.full(lx.size, mass), lx))) / (np.log(10)*e[inside])
        # E>m has exactly no annihilation photons at the retained zero-velocity order.
        return result


class DwarfSED:
    """Authors' 14-year Fermi release, binwise scanned likelihood, approximate recast.

    Uses e_ref and each bin's reference spectrum normalization. This retains the
    within-bin reference-shape approximation; it does NOT rebuild photon events.
    Joint use requires the explicit separation/correlation contract below.
    """
    def __init__(self, directory, name="Draco"):
        from astropy.io import fits
        catalogue = list(csv.DictReader(io.StringIO(checked_file(directory, "dSphs.csv").decode())))
        matches = [r for r in catalogue if r["name"] == name]
        if len(matches) != 1:
            raise UnsupportedInput("Dwarf absent/ambiguous in released J catalogue")
        row = matches[0]
        self.name, self.log10j, self.j_sigma = name, float(row["log10_J"]), float(row["J_sigma"])
        self.ra_deg, self.dec_deg = float(row['RA']), float(row['Dec'])
        with tarfile.open(fileobj=io.BytesIO(checked_file(directory, "dSphs.tar.gz"))) as tar:
            # Read one known member, never extract arbitrary archive paths.
            raw = tar.extractfile(f"dSphs/SEDs/{name}_sed.fits").read()
        self.sed_sha256 = hashlib.sha256(raw).hexdigest()
        with fits.open(io.BytesIO(raw), memmap=False) as hdus:
            tab = hdus["SED"]
            if tab.columns["e_ref"].unit != "MeV" or tab.columns["ref_dnde"].unit != "cm-2 MeV-1 ph s-1":
                raise UnsupportedInput("SED units differ from this adapter")
            self.energy_GeV = np.array(tab.data["e_ref"], float)/1000
            self.ref_dnde = np.array(tab.data["ref_dnde"], float)
            self.norm = np.array(tab.data["norm_scan"], float)
            self.loglike = np.array(tab.data["dloglike_scan"], float)
        if (not all(np.isfinite(x).all() for x in (self.energy_GeV, self.ref_dnde, self.norm, self.loglike))
                or np.any(self.ref_dnde <= 0) or np.any(np.diff(self.norm, axis=1) <= 0)
                or np.any(self.norm[:, 0] != 0) or self.j_sigma <= 0):
            raise UnsupportedInput("SED scan or J catalogue failed validation")

    def log_likelihood(self, flux_per_MeV):
        flux = np.asarray(flux_per_MeV, float)
        if flux.shape != self.energy_GeV.shape or not np.isfinite(flux).all() or np.any(flux < 0):
            raise UnsupportedInput("Flux must be finite, nonnegative, one value per SED bin")
        norm = flux/self.ref_dnde
        if np.any(norm > self.norm[:, -1]):
            raise UnsupportedInput("Signal outside released flux scan: no extrapolation or clamping")
        return float(sum(np.interp(v, x, y) for v, x, y in zip(norm, self.norm, self.loglike)))

    def profile_j(self, nominal_flux):
        """Profile one Gaussian auxiliary in log10 J within predeclared +/-5 sigma.

        Evaluate all interpolation breakpoints and minimize on each interval.
        A boundary optimum is explicitly reported; this is not a confidence limit.
        """
        flux = np.asarray(nominal_flux, float)
        # Validate signs/shape without requiring nominal flux to be inside the scan.
        self.log_likelihood(np.zeros_like(flux))
        if not np.isfinite(flux).all() or np.any(flux < 0):
            raise UnsupportedInput("Invalid nominal flux")
        lo, hi = -5*self.j_sigma, 5*self.j_sigma
        positive = flux > 0
        if np.any(positive):
            hi = min(hi, float(np.min(np.log10(self.norm[positive, -1]*self.ref_dnde[positive]/flux[positive]))))
        if hi <= lo:
            raise UnsupportedInput("No admissible J in the declared profile domain")
        edges = [lo, hi, 0.] if lo < 0 < hi else [lo, hi]
        for f, ref, norm in zip(flux, self.ref_dnde, self.norm):
            if f > 0:
                edges.extend(x for x in np.log10(norm[1:]*ref/f) if lo < x < hi)
        edges = sorted(set(edges))
        # Step just inside the finite grid endpoint to avoid floating-roundoff overflow.
        hi_eval = np.nextafter(hi, lo)
        def nll(delta):
            delta = min(delta, hi_eval)
            return -self.log_likelihood(flux*10**delta) + .5*(delta/self.j_sigma)**2
        candidates = [(nll(x), x) for x in edges]
        for a, b in zip(edges[:-1], edges[1:]):
            r = minimize_scalar(nll, bounds=(a, b), method="bounded", options={"xatol": 1e-10})
            if not r.success:
                raise ArithmeticError("J minimization failed")
            candidates.append((float(r.fun), float(r.x)))
        value, delta = min(candidates)
        null = self.log_likelihood(np.zeros_like(flux))
        return dict(log10J=self.log10j+delta, delta_nll_vs_null=value+null,
                    profile_bounds_log10J=[self.log10j+lo, self.log10j+hi],
                    boundary_optimum=bool(min(abs(delta-lo), abs(delta-hi)) < 1e-6),
                    global_pvalue=None)


def photon_flux(card, yields, sed):
    """Symmetric Dirac density convention rho=rho_chi+rho_antichi.

    dPhi/dE = J/(16 pi m^2) sum_f sigma_v_f dN_f/dE.
    Factor 1/1000 converts per GeV to per MeV. No free spectral normalization.
    """
    rates = card.sigma_v_by_flavour()
    weighted = sum(rate*yields.dnde(card.m_chi_GeV, sed.energy_GeV,
                                    "q" if q in ("u", "d", "s") else q)
                   for q, rate in rates.items())
    return 10**sed.log10j/(16*np.pi*card.m_chi_GeV**2)*weighted/1000


class DwarfJointSED:
    """Conditional product of well-separated released SEDs, common particle card.

    The authors used 10x10 degree analysis ROIs. A conservative >=30 degree
    centre separation avoids their event overlap (and the 15x15 source-model
    fields). Geometry does not certify independent diffuse/calibration/J errors:
    this approximation must be explicitly accepted. J auxiliaries are included
    once each; no published combined limit is multiplied in again.
    """
    def __init__(self, directory, names, *, accept_conditional_independence=False):
        if not accept_conditional_independence:
            raise UnsupportedInput('Joint SED requires an explicit conditional-independence assumption')
        if not 2 <= len(names) <= 8 or len(set(names)) != len(names):
            raise UnsupportedInput('Require 2--8 distinct dwarf names')
        self.seds = [DwarfSED(directory, name) for name in names]
        self.separations = []
        for i, first in enumerate(self.seds):
            for second in self.seds[i+1:]:
                ra, rb, da, db = np.radians([first.ra_deg, second.ra_deg, first.dec_deg, second.dec_deg])
                first_direction = np.array([np.cos(da)*np.cos(ra), np.cos(da)*np.sin(ra), np.sin(da)])
                second_direction = np.array([np.cos(db)*np.cos(rb), np.cos(db)*np.sin(rb), np.sin(db)])
                angle = float(np.degrees(np.arctan2(np.linalg.norm(np.cross(first_direction, second_direction)),
                                                     first_direction@second_direction)))
                if angle < 30:
                    raise UnsupportedInput(f'ROI overlap risk: {first.name}/{second.name}, separation={angle:.3f} deg')
                self.separations.append(dict(names=[first.name, second.name], degrees=angle))

    def evaluate(self, card, yields):
        parts = {sed.name: sed.profile_j(photon_flux(card, yields, sed)) for sed in self.seds}
        return dict(delta_nll_vs_null=sum(r['delta_nll_vs_null'] for r in parts.values()),
                    per_dwarf=parts, separations=self.separations, shared_particle_card=card.model_dump(),
                    nuisance='one independent log10J auxiliary per dwarf; instrument/diffuse/PPPC correlations omitted',
                    status='conditional_approximation', inference_tier='approximate_recast', global_pvalue=None,
                    boundary_optimum=any(r['boundary_optimum'] for r in parts.values()))


def cms_readiness(directory):
    """Validate available 66-bin recast inputs; NEVER return a collider score."""
    root = ET.fromstring(checked_file(directory, "cms_exo_20_004.info"))
    regions = root.findall("region")
    ids = [r.attrib["id"] for r in regions]
    obs = np.array([float(r.findtext("nobs")) for r in regions])
    bg = np.array([float(r.findtext("nb")) for r in regions])
    errors = np.array([float(r.findtext("deltanb")) for r in regions])
    rows = [{c.attrib["region"]: float(c.text) for c in r.findall("covariance")} for r in regions]
    if len(set(ids)) != len(ids) or any(set(row) != set(ids) for row in rows):
        raise UnsupportedInput("Duplicate CMS regions or incomplete covariance")
    cov = np.array([[r[k] for k in ids] for r in rows])
    if (not all(np.isfinite(a).all() for a in (obs, bg, errors, cov)) or np.any(obs < 0)
            or np.any(obs != np.floor(obs)) or np.any(bg < 0)
            or not np.allclose(cov, cov.T, atol=1e-8, rtol=1e-12)
            or not np.allclose(np.diag(cov), errors**2, rtol=1e-10)):
        raise UnsupportedInput("Invalid CMS recast counts/covariance")
    smallest = float(np.linalg.eigvalsh(cov).min())
    if smallest <= 0:
        raise UnsupportedInput("CMS covariance not positive definite")
    return dict(status="blocked_for_scoring", bins=len(ids), covariance_min_eigenvalue=smallest,
                data_sha256=PINNED["cms_exo_20_004.info"], likelihood=None,
                blockers=["validate final analysis selections and signal acceptance",
                          "verify background/covariance conditioning against official release"],
                provenance="public MadAnalysis recast input, not full CMS workspace")
