"""Shared-amplitude LZ + released dwarf SED likelihood, approximate recast.

Only the existing ELASTIC Dirac/vector/quark card is eligible. Selected LZ
yield mu is a coordinate for g_chi, not an independent gamma normalization.
Mass, pole and g_quark are fixed for each finite-menu comparison. No Lagrangian.
"""
import numpy as np
from scipy.optimize import minimize, nnls
from .cross_scale import VectorBenchmark, UnsupportedInput, photon_flux
from .experiment_likelihood import ExperimentLikelihood

VERSION = 'lz-fermi-shared-amplitude-1.0.0'


def sed_value_gradient(sed, flux):
    """Piecewise-linear released scan, subtracting its exact zero-flux value.

    Returns delta NLL and derivative with respect to differential flux per MeV.
    No smoothing, extrapolation, floors or negative-NLL clipping. The derivative
    at a knot is the right derivative (left at the final supported endpoint).
    """
    flux = np.asarray(flux, float)
    if flux.shape != sed.energy_GeV.shape or not np.isfinite(flux).all() or np.any(flux < 0):
        raise UnsupportedInput('Invalid differential photon flux')
    norm = flux/sed.ref_dnde
    if np.any(norm > sed.norm[:, -1]):
        raise UnsupportedInput('SED scan support exceeded; no extrapolation')
    bins = np.arange(len(norm))
    indices = np.array([min(np.searchsorted(x, v, side='right')-1, len(x)-2)
                        for v, x in zip(norm, sed.norm)])
    x0 = sed.norm[bins, indices]
    y0 = sed.loglike[bins, indices]
    slope = (sed.loglike[bins, indices+1]-y0)/(sed.norm[bins, indices+1]-x0)
    difference = (y0-sed.loglike[:, 0])+slope*(norm-x0)
    return -float(difference.sum()), -slope/sed.ref_dnde


class SharedVectorGamma:
    """Analytic common-coupling flux and two independent log10 J auxiliaries.

    At mu/Sref=a, g_chi=g_ref*sqrt(a) and Gamma=Gamma_q+a*Gamma_chi_ref.
    sigma*v therefore scales as a*D_ref/D(a), not simply as a. Off resonance
    and Gamma/M<=0.1 guarantee flux monotonicity on the declared strength domain.
    """
    def __init__(self, card, reference_selected_count, joint_seds, yields, max_selected=100.):
        if card.form != 'vector_quark' or card.elementary is None or card.delta_keV:
            raise UnsupportedInput('No elementary annihilation amplitude for this nucleon card')
        q = card.elementary
        if q.g_chi <= 0 or q.g_quark <= 0 or reference_selected_count <= 0:
            raise UnsupportedInput('This comparison requires positive nonzero reference couplings/count')
        self.card, self.q, self.sref = card, q, float(reference_selected_count)
        self.seds, self.separations = joint_seds.seds, joint_seds.separations
        self.sigmas = np.array([s.j_sigma for s in self.seds])
        zero = VectorBenchmark.model_validate(q.model_dump() | {'g_chi': 0.})
        self.gamma_q = zero.width()
        self.gamma_chi = q.width()-self.gamma_q
        self.d0 = (q.mediator_GeV**2-4*q.m_chi_GeV**2)**2
        self.dref = self.d0+(q.mediator_GeV*q.width())**2
        self.flux_ref = [photon_flux(q, yields, s) for s in self.seds]
        max_gchi = 1.
        if self.gamma_chi > 0:
            max_gchi = min(1., q.g_chi*np.sqrt((.1*q.mediator_GeV-self.gamma_q)/self.gamma_chi))
        self.upper = min(float(max_selected), self.sref*(max_gchi/q.g_chi)**2)
        if not np.isfinite(self.upper) or self.upper <= 0:
            raise UnsupportedInput('No finite shared-coupling strength domain')
        # Require the full declared optimization rectangle to be supported.
        # No dynamic scan-edge clipping or silently shrunken J prior.
        self.scan_max_fractions = []
        for sed, f, sigma in zip(self.seds, self.flux(self.upper)[0], self.sigmas):
            ratio = float(np.max(f*10**(5*sigma)/(sed.norm[:, -1]*sed.ref_dnde)))
            self.scan_max_fractions.append(ratio)
            if ratio >= 1:
                raise UnsupportedInput('Declared strength/J domain exceeds released SED support')

    def fitted_card(self, mu):
        if not np.isfinite(mu) or not 0 <= mu <= self.upper:
            raise UnsupportedInput('Strength outside shared-amplitude domain')
        return VectorBenchmark.model_validate(self.q.model_dump() | {
            'g_chi': self.q.g_chi*np.sqrt(mu/self.sref)})

    def flux(self, mu):
        if not np.isfinite(mu) or mu < 0:
            raise UnsupportedInput('Invalid common strength')
        a = mu/self.sref
        width = self.gamma_q+a*self.gamma_chi
        den = self.d0+(self.q.mediator_GeV*width)**2
        dden = 2*self.q.mediator_GeV**2*width*self.gamma_chi
        factor = a*self.dref/den
        derivative = self.dref*(den-a*dden)/den**2/self.sref
        return [f*factor for f in self.flux_ref], [f*derivative for f in self.flux_ref]

    def compute(self, mu, shifts):
        shifts = np.asarray(shifts, float)
        if shifts.shape != self.sigmas.shape or not np.isfinite(shifts).all() or np.any(abs(shifts) > 5*self.sigmas):
            raise UnsupportedInput('J auxiliary outside predeclared five-sigma domain')
        if not 0 <= mu <= self.upper:
            raise UnsupportedInput('Common strength outside bounds')
        flux, derivative = self.flux(mu)
        value, dmu, dj, parts = 0., 0., [], {}
        for sed, f, df, shift, sigma in zip(self.seds, flux, derivative, shifts, self.sigmas):
            f = f*10**shift; df = df*10**shift
            v, grad = sed_value_gradient(sed, f)
            aux = .5*(shift/sigma)**2
            value += v+aux; dmu += float(grad@df)
            dj.append(float(grad@(np.log(10)*f))+shift/sigma**2)
            parts[sed.name] = dict(sed_delta_nll=v, j_auxiliary_nll=aux,
                delta_nll_vs_null=v+aux, log10J=sed.log10j+float(shift),
                differential_flux_per_MeV=f.tolist(),
                max_scan_fraction=float(np.max(f/(sed.norm[:, -1]*sed.ref_dnde))))
        return float(value), float(dmu), np.array(dj), parts


class LZFermiJoint:
    def __init__(self, spec, gamma):
        self.lz = ExperimentLikelihood(spec)
        self.gamma = gamma
        self.mu_index = self.lz.index['signal_strength']
        if self.lz.lower[self.mu_index] != 0 or self.lz.upper[self.mu_index] != gamma.upper:
            raise ValueError('LZ and gamma must use exactly the same physical strength bounds')
        self.names = self.lz.names+tuple('delta_log10J_'+s.name for s in gamma.seds)
        self.lower = np.r_[self.lz.lower, -5*gamma.sigmas]
        self.upper = np.r_[self.lz.upper, 5*gamma.sigmas]
        self.initial = np.r_[self.lz.initial, np.zeros(len(gamma.seds))]
        self.F = np.column_stack((self.lz.F, np.zeros((len(self.lz.F), len(gamma.seds)))))
        self.offsets = self.lz.offsets

    def compute(self, x):
        x = np.asarray(x, float)
        if x.shape != self.lower.shape or not np.isfinite(x).all() or np.any(x < self.lower) or np.any(x > self.upper):
            raise ValueError('Joint parameter vector outside bounds')
        n = len(self.lz.names)
        fractions = self.offsets+self.F@x
        if np.any(fractions < 0) or np.any(fractions > 1):
            raise ValueError('Invalid exclusive LZ transfer fractions')
        v, g, _, _ = self.lz._compute(x[:n])
        fv, fmu, fj, _ = self.gamma.compute(x[self.mu_index], x[n:])
        g = np.r_[g, fj]; g[self.mu_index] += fmu
        return float(v+fv), g

    def evaluate(self, x):
        value, _ = self.compute(x)
        n = len(self.lz.names); lz = self.lz.evaluate(dict(zip(self.lz.names, map(float, x[:n]))))
        fermi, _, _, parts = self.gamma.compute(x[self.mu_index], x[n:])
        return dict(nll=value, lz_nll=lz['nll'], fermi_delta_nll_vs_null=fermi,
            parameter_values=dict(zip(self.names, map(float, x))), lz_evaluation=lz,
            per_dwarf=parts, fitted_particle_card=self.gamma.fitted_card(x[self.mu_index]).model_dump(),
            likelihood_version=VERSION, inference_tier=self.lz.spec.inference_tier,
            official_reproduction=False, local_pvalue=None, global_pvalue=None)

    def profile(self, *, warm=None, max_evaluations=2400, max_iterations=700, tolerance=5e-5):
        """Continuous bounded SLSQP of LZ nuisances, common coupling and both Js.

        No claim of global optimality; retains two feasible starts, finite budgets
        and explicit first-order KKT residual, including active transfer bounds.
        The piecewise SED slopes are audited at reported endpoints separately.
        """
        if not 3 <= max_evaluations <= 10000 or not 1 <= max_iterations <= 5000 or not 0 < tolerance <= 1e-4:
            raise ValueError('Invalid finite profile budget/tolerance')
        x0 = self.initial.copy() if warm is None else np.asarray(warm, float).copy()
        self.compute(x0)
        cache = {}; best = None; records = []; exhausted = False
        class Budget(Exception): pass
        def calc(x):
            nonlocal best
            key = tuple(x)
            if key in cache: return cache[key]
            if len(cache) >= max_evaluations: raise Budget()
            try: v, g = self.compute(x)
            except ValueError: v, g = float('inf'), np.zeros(len(x))
            if np.isfinite(v) and (best is None or v < best[0]): best = (v, x.copy(), g.copy())
            cache[key] = (v, g); return v, g
        constraints = [dict(type='ineq', fun=lambda x: np.r_[self.offsets+self.F@x, 1-self.offsets-self.F@x],
                            jac=lambda x: np.vstack([self.F, -self.F]))]
        alt = x0.copy()
        for i, p in enumerate(self.lz.spec.parameters):
            if p.role != 'tagging': alt[i] = min(self.upper[i], max(self.lower[i], .8*x0[i]+.05))
        alt[len(self.lz.names):] = 0.
        try:
            for start in (x0, alt):
                r = minimize(calc, start, jac=True, method='SLSQP', bounds=list(zip(self.lower, self.upper)),
                    constraints=constraints, options={'maxiter': max_iterations, 'ftol': 1e-11})
                records.append(dict(success=bool(r.success), message=str(r.message), iterations=int(r.nit)))
                calc(r.x)
        except Budget: exhausted = True
        if best is None:
            return dict(converged=False, status='no_finite_point', evaluation=None, optimizer_evaluations=len(cache))
        _, x, g = best; normals = []; active = []
        for i, name in enumerate(self.names):
            unit = np.eye(len(x))[i]
            if x[i]-self.lower[i] <= 1e-7: normals.append(unit); active.append(name+':lower')
            if self.upper[i]-x[i] <= 1e-7: normals.append(-unit); active.append(name+':upper')
        for row, f in zip(self.F, self.offsets+self.F@x):
            if f <= 1e-7: normals.append(row)
            if 1-f <= 1e-7: normals.append(-row)
        stationarity = g.copy()
        if normals:
            a = np.array(normals).T
            multipliers, _ = nnls(a, g, maxiter=10000)
            stationarity -= a@multipliers
        kkt = float(np.max(abs(stationarity)))
        passed = not exhausted and any(r['success'] for r in records) and kkt <= tolerance
        return dict(converged=bool(passed), status='converged' if passed else ('budget_exhausted' if exhausted else 'not_converged'),
            evaluation=self.evaluate(x), optimizer_evaluations=len(cache), optimizer_records=records,
            kkt_residual=kkt, gradient_tolerance=tolerance, active_bounds=active,
            global_optimum_certified=False, global_pvalue=None)
