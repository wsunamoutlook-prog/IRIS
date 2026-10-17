"""Explicitly synthetic response, unrelated to LZ NEST or its event error."""
import numpy as np
from scipy.special import ndtr
from .schemas import digest

RESPONSE_VERSION = "synthetic-gaussian-0.7keV-eff-v1"


def efficiency(e):
    e = np.asarray(e)
    return .8 / (1 + np.exp(-(e-3)/.6))


def response_matrix(true_energy, observed_edges, sigma_keV=.7):
    e, edges = np.asarray(true_energy), np.asarray(observed_edges)
    if e.ndim!=1 or edges.ndim!=1 or len(e)<2 or len(edges)<2 or not np.all(np.isfinite(e)) or not np.all(np.isfinite(edges)) or not np.isfinite(sigma_keV) or sigma_keV <= 0 or np.any(np.diff(edges) <= 0) or np.any(np.diff(e) <= 0):
        raise ValueError("Positive resolution and increasing grids required")
    p = np.diff(ndtr((edges[:, None]-e[None, :])/sigma_keV), axis=0)
    return p*efficiency(e)[None, :]


def convolve(e, rate, edges, exposure, sigma_keV=.7):
    rate=np.asarray(rate,float)
    if rate.shape!=np.asarray(e).shape or not np.all(np.isfinite(rate)) or not np.isfinite(exposure) or exposure <= 0 or np.any(rate < 0):
        raise ValueError("Positive exposure and nonnegative spectrum required")
    return exposure*np.trapezoid(response_matrix(e, edges, sigma_keV)*rate[None,:], e, axis=1)


def synthetic_dataset(seed, exposure, injection_scale=0, backend=None, analysis_id="synthetic-xe-v1"):
    from .physics import recoil_rate
    from .schemas import ModelSpec, Term
    e = np.linspace(.05,38,512)
    edges = np.linspace(2,30,15)
    centers = (edges[1:]+edges[:-1])/2
    background = 5*np.exp(-centers/14)+.3
    injection = ModelSpec(terms=(Term(operator="O1",proton=1e-9,neutron=1e-9),))
    if backend is not None:
        injection=ModelSpec.model_validate({**injection.model_dump(),"applicability":"archived_one_body_elastic_low_energy"})
    rate=backend.rate(e,injection) if backend else recoil_rate(e,injection)
    s = convolve(e,rate,edges,exposure)*injection_scale
    counts = np.random.default_rng(seed).poisson(background+s)
    d = dict(inference_tier="synthetic_test", source="project-generated Poisson sample; NOT LZ",
             seed=seed, exposure_kg_day=exposure, edges_keV=edges.tolist(), counts=counts.tolist(),
             background=background.tolist(), injection_signal=s.tolist(), injection_model=injection.model_dump(mode="json"),
             injection_scale=injection_scale, true_grid_keV=e.tolist(), response_version=RESPONSE_VERSION,
             sigma_keV=.7, background_aux_observation=1.0, background_aux_sigma=.2)
    d.update(analysis_id=analysis_id,target=backend.target if backend else "natural_xenon",
             nuclear_backend="wimpydd_archive" if backend else "helm",
             nuclear_response_hash=backend.response_hash if backend else None)
    d["dataset_hash"] = digest(d)
    return d

