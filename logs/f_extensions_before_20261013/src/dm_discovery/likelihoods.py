import numpy as np
from scipy.special import gammaln, xlogy
from scipy.optimize import minimize, minimize_scalar
from scipy.stats import beta

LIKELIHOOD_VERSION = "binned-poisson-Gaussian-bg-v3"


def poisson_nll(counts, expectation):
    n, mu = np.asarray(counts, float), np.asarray(expectation, float)
    if not np.all(np.isfinite(n)) or n.shape != mu.shape or np.any(n < 0) or np.any(n != np.floor(n)):
        raise ValueError("Counts must be nonnegative integers with matching shape")
    if np.any(~np.isfinite(mu)) or np.any(mu < 0):
        raise ValueError("Invalid Poisson expectation")
    if np.any((mu == 0) & (n > 0)):
        return float("inf")
    return float(np.sum(mu-xlogy(n,mu)+gammaln(n+1)))


def _extended_inputs(mu_s, mu_b, signal, background, auxiliary):
    s,b=np.asarray(signal,float),np.asarray(background,float)
    if not all(np.isfinite(x) for x in (mu_s,mu_b,auxiliary)) or min(mu_s,mu_b)<0:
        raise ValueError('Finite nonnegative yields and finite auxiliary NLL required')
    if s.ndim!=1 or s.shape!=b.shape or not np.all(np.isfinite(s)) or not np.all(np.isfinite(b)) or np.any(s<0) or np.any(b<0):
        raise ValueError('Finite nonnegative event densities on the same ROI required')
    return s,b


def extended_nll(mu_s, mu_b, signal_density, background_density, auxiliary=0):
    """Legacy intensity interface: arrays are mu_s*f_s(x) and mu_b*f_b(x).
    Despite historical parameter names, these are ALREADY yield-weighted
    intensities per observable unit. Their ROI integrals must be mu_s/mu_b.
    Use extended_pdf_nll for normalized PDFs. Event values alone cannot prove
    ROI normalization; the caller must establish it from the full model.
    The parameter-independent event-count factorial is omitted.
    """
    s,b=_extended_inputs(mu_s,mu_b,signal_density,background_density,auxiliary)
    if (mu_s==0 and np.any(s!=0)) or (mu_b==0 and np.any(b!=0)):
        raise ValueError('A zero component yield requires zero weighted intensity')
    z=s+b
    if np.any(z<=0):return float('inf')
    return float(mu_s+mu_b-np.log(z).sum()+auxiliary)


def extended_pdf_nll(mu_s, mu_b, signal_pdf, background_pdf, auxiliary=0):
    """Extended unbinned NLL from PDFs each normalized to one on the same ROI.
    Intensities are weighted once here. Units: event yield times density/unit.
    Empty event arrays still contribute mu_s+mu_b. No experimental model is
    loaded by this mathematical helper.
    """
    s,b=_extended_inputs(mu_s,mu_b,signal_pdf,background_pdf,auxiliary)
    # logaddexp avoids underflow in tiny mixture terms and handles zero yields.
    with np.errstate(divide='ignore'):
        log_intensity=np.logaddexp(np.log(mu_s)+np.log(s),np.log(mu_b)+np.log(b))
    if np.any(np.isneginf(log_intensity)):return float('inf')
    return float(mu_s+mu_b-log_intensity.sum()+auxiliary)


def profiled_nll(counts, signal, background, aux=1., aux_sigma=.2):
    counts=np.asarray(counts,float);signal=np.asarray(signal,float);background=np.asarray(background,float)
    if counts.shape!=signal.shape or signal.shape!=background.shape or not np.all(np.isfinite(signal)) or not np.all(np.isfinite(background)) or np.any(signal<0) or np.any(background<0) or not np.isfinite(aux) or not np.isfinite(aux_sigma) or aux_sigma<=0:
        raise ValueError("Invalid profile-likelihood inputs")
    poisson_nll(counts,signal+background)  # validate counts even for impossible bins
    if np.any((counts>0)&(signal==0)&(background==0)):
        return float('inf'),float(np.clip(aux,0.,5.))
    def objective(scale):
        return poisson_nll(counts, signal+scale*background)+.5*((scale-aux)/aux_sigma)**2
    opt = minimize_scalar(objective, bounds=(0.,5.), method="bounded", options={"xatol":1e-8})
    # The bounded solver excludes endpoints. Include physical zero and the
    # explicitly declared nuisance upper bound as candidates.
    value,scale=min([(float(opt.fun),float(opt.x)),(objective(0.),0.),(objective(5.),5.)])
    return float(value),float(scale)


def fit_fixed_template(counts, signal, background, aux):
    """Used only for fixed-template smoke toys; does not calibrate model selection."""
    null,b0 = profiled_nll(counts,np.zeros_like(signal),background,aux)
    def f(x):
        return poisson_nll(counts,x[0]*signal+x[1]*background)+.5*((x[1]-aux)/.2)**2
    fits = [minimize(f,[s,b0],bounds=[(0,100),(0,5)],method="L-BFGS-B") for s in (0.,1.,10.)]
    best = min(fits,key=lambda z:z.fun)
    if not np.isfinite(best.fun) or best.fun>=null:
        return 0.,0.
    return float(2*(null-best.fun)),float(best.x[0])


def smoke_toys(background, signal, observed, seed, n_toys):
    rng = np.random.default_rng(seed)
    observed_ts,_ = fit_fixed_template(observed,signal,background,1.)
    b_ts,inj_strength = [],[]
    for _ in range(n_toys):
        # Auxiliary measurement fluctuates too; true nuisance remains 1.
        aux = float(rng.normal(1,.2))
        ts,_ = fit_fixed_template(rng.poisson(background),signal,background,aux)
        b_ts.append(ts)
        _,strength = fit_fixed_template(rng.poisson(background+10*signal),signal,background,float(rng.normal(1,.2)))
        inj_strength.append(strength)
    k = int(sum(t >= observed_ts for t in b_ts))
    interval = [0. if k == 0 else float(beta.ppf(.025,k,n_toys-k+1)),
                1. if k == n_toys else float(beta.ppf(.975,k+1,n_toys-k))] if n_toys else None
    return dict(purpose="fixed-template engineering smoke; NOT global significance or coverage",
                n_background_toys=n_toys,n_injection_toys=n_toys,seed=seed,observed_ts=observed_ts,
                exceedances=k,p_plus_one=(k+1)/(n_toys+1) if n_toys else None,
                binomial_95_interval=interval,background_ts=b_ts,injection_strength=inj_strength,
                injected_strength=10.,global_pvalue=None,
                global_pvalue_reason="Adaptive structure/mass/channel search not calibrated")
