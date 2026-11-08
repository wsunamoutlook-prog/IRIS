"""Derived diagnostics of an existing joint fit; never refit or change its score."""
import copy
import json
from pathlib import Path
import numpy as np
from scipy.special import gammaln, xlogy
from .schemas import digest

VERSION = 'profiled-bin-feedback-1'
SCIENCE_SAMPLES = ('science', 'prompt', 'delayed')


def check_feedback_budget(max_bytes):
    # Current frozen 2869-bin six-digit view is ~170 kB, grammar ~26 kB;
    # leave headroom for run metadata and essential failure witnesses.
    if max_bytes < 240000:
        raise ValueError('Complete frozen-LZ bin feedback requires max_context_bytes >= 240000; use 300000 in a new run. No provider call has been made by this check.')
    return dict(minimum=240000,configured=max_bytes,scope='Current frozen LZ grid; each actual serialized context is also checked')


def poisson_terms(observed, expected):
    """Absolute Poisson NLL and signed sqrt(deviance), including empty bins.

    The tiny-difference series avoids subtracting nearly equal delta/log1p.
    An impossible positive observation at mu=0 is an error, not a floored bin.
    """
    n, m = np.asarray(observed, float), np.asarray(expected, float)
    if n.shape != m.shape or not np.isfinite(n).all() or not np.isfinite(m).all():
        raise ArithmeticError('Invalid feedback count arrays')
    if np.any(n < 0) or np.any(n != np.floor(n)) or np.any(m < 0):
        raise ArithmeticError('Invalid feedback Poisson domain')
    if np.any((m == 0) & (n > 0)):
        raise ArithmeticError('Impossible count in feedback: n>0, mu=0')
    half = m.copy(); nz = n > 0
    d = (m[nz] - n[nz]) / n[nz]
    close = np.abs(d) < 1e-3
    terms = np.empty_like(d)
    # delta - log(1+delta), through degree 8; <1e-27 absolute remainder here.
    z = d[close]
    terms[close] = n[nz][close] * z*z * (1/2 + z*(-1/3 + z*(1/4 + z*(-1/5 + z*(1/6 + z*(-1/7 + z/8))))))
    mid = (~close) & (np.abs(d) < .5)
    terms[mid] = n[nz][mid] * (d[mid] - np.log1p(d[mid]))
    far = ~(close | mid)
    terms[far] = m[nz][far] - n[nz][far] + xlogy(n[nz][far], n[nz][far]) - xlogy(n[nz][far], m[nz][far])
    half[nz] = terms
    if not np.isfinite(half).all() or np.any(half < 0):
        raise ArithmeticError('Unresolved feedback Poisson deviance')
    constant = n - xlogy(n, n) + gammaln(n + 1)
    return half + constant, np.sign(n-m)*np.sqrt(2*half), half


def grid_metadata(x_edges, y_edges):
    x, y = np.asarray(x_edges, float), np.asarray(y_edges, float)
    if any(a.ndim != 1 or len(a)<2 or not np.isfinite(a).all() or np.any(np.diff(a)<=0) for a in (x,y)):
        raise ValueError('Invalid diagnostic grid')
    identity = dict(x=x.tolist(), y=y.tolist(), order='C',
        coordinates='S1c_phd_log10S2c_phd', last_edge='inclusive')
    return dict(**identity, shape=[len(x)-1,len(y)-1], binning_id=digest(identity))


def build_feedback(engine, null, fit, grid):
    """Use actual jointly profiled predictions and auxiliary NLL (covariance intact)."""
    n=np.asarray(engine.base.counts,float); keep=np.asarray(engine.keep,bool)
    mu0=np.asarray(null['expected'],float); mu=np.asarray(fit['expected'],float)
    if n.shape!=keep.shape or n.shape!=mu.shape or n.shape!=mu0.shape:
        raise ArithmeticError('Feedback prediction/mask size mismatch')
    # Excluded bins are retained with raw predictions, but have no NLL/residual/q.
    nll0,r0,h0=poisson_terms(n[keep],mu0[keep]); nll,r,h=poisson_terms(n[keep],mu[keep])
    dq=2*(h0-h)
    aux0=float(null['auxiliary_nll']);aux=float(fit['auxiliary_nll'])
    q=2*(null['nll']-fit['nll']); q_aux=2*(aux0-aux)
    recon=float(dq.sum()+q_aux)
    for expected, actual in ((nll0.sum()+aux0,null['nll']),(nll.sum()+aux,fit['nll']),(recon,q)):
        if not np.isfinite(expected) or not np.isclose(expected,actual,atol=1e-7,rtol=1e-9):
            raise ArithmeticError('Bin feedback does not reconstruct the recorded joint likelihood')
    arrays=dict(observed=n.tolist(),expected=mu.tolist(),expected_null=mu0.tolist(),included=keep.tolist())
    for key,values in dict(nll=nll,nll_null=nll0,residual=r,residual_null=r0,delta_q=dq).items():
        cells=[None]*len(n)
        for i,v in zip(np.flatnonzero(keep),values):cells[int(i)]=float(v)
        arrays[key]=cells
    samples=[];covered=[];tops=[]
    for sample in engine.spec.samples:
        sl=engine.base.slices[sample.name];indices=list(range(sl.start,sl.stop));covered.extend(indices)
        a={k:v[sl] for k,v in arrays.items()}
        if len(indices)!=len(sample.counts):raise ValueError('Sample feedback size mismatch')
        two_d=sample.name in SCIENCE_SAMPLES
        if two_d and (sample.binning_id!=grid['binning_id'] or len(indices)!=np.prod(grid['shape'])):
            raise ValueError('Diagnostic grid/hash differs from observed sample')
        totals={k:float(sum(v for v in a[k] if v is not None)) for k in ('nll','nll_null','delta_q')}
        totals.update(observed=int(sum(v for v,k in zip(a['observed'],a['included']) if k)),
                      expected=float(sum(v for v,k in zip(a['expected'],a['included']) if k)),
                      expected_null=float(sum(v for v,k in zip(a['expected_null'],a['included']) if k)))
        meta=dict(name=sample.name,event_sample_id=sample.event_sample_id,selection_id=sample.selection_id,
            binning_id=sample.binning_id,layout='S1c_log10S2c' if two_d else 'indexed_control',
            shape=grid['shape'] if two_d else [len(indices)],totals=totals)
        samples.append(dict(**meta,**a))
        for i,included in enumerate(a['included']):
            if not included:continue
            row=dict(sample=sample.name,bin=i,**{k:a[k][i] for k in ('observed','expected','residual','delta_q','nll')})
            if two_d:
                ix,iy=divmod(i,grid['shape'][1])
                row.update(ix=ix,iy=iy,S1c_edges=grid['x'][ix:ix+2],log10S2c_edges=grid['y'][iy:iy+2])
            tops.append(row)
    if covered!=list(range(len(n))):raise ValueError('Noncontiguous/duplicated feedback sample layout')
    summary=dict(q=q,q_bins=float(dq.sum()),q_aux=q_aux,reconstruction_error=recon-q,
        auxiliary_nll=aux,auxiliary_nll_null=aux0,
        samples=[{k:s[k] for k in ('name','layout','shape','totals')} for s in samples],
        worst_residuals=sorted(tops,key=lambda a:abs(a['residual']),reverse=True)[:8],
        largest_gains=sorted(tops,key=lambda a:a['delta_q'],reverse=True)[:8],
        largest_losses=sorted(tops,key=lambda a:a['delta_q'])[:8])
    return dict(version=VERSION,grid=grid,samples=samples,summary=summary,
        parameters=dict(null=null['parameters'],fitted=fit['parameters']),
        definitions=dict(nll='mu - n*log(mu) + log(n!), empty bin = mu',
            residual='sign(n-mu)*sqrt(2*(mu-n+n*log(n/mu))), not a Gaussian sigma',
            delta_q='2*(NLL_null_bin-NLL_fitted_bin); includes background re-profiling',
            q_aux='2*(auxiliary_NLL_null-auxiliary_NLL_fit); covariance constraints are kept jointly',
            scope='Conditional approximate recast; no binwise significance, goodness-of-fit calibration or global p-value'),
        dataset_hash=engine.dataset_hash,likelihood_hash=engine.likelihood_hash,
        inference_tier='approximate_recast',global_pvalue=None)


def provider_view(feedback):
    """All bins for one selected fit; six significant digits are explicitly labeled."""
    out=copy.deepcopy(feedback)
    for s in out['samples']:
        for key in ('expected_null','nll_null','residual_null'):s.pop(key)
    def rounded(x):
        if isinstance(x,float):return float(format(x,'.6g'))
        if isinstance(x,list):return [rounded(v) for v in x]
        if isinstance(x,dict):return {k:rounded(v) for k,v in x.items()}
        return x
    out=rounded(out)
    out['precision']=dict(significant_digits=6,full_precision_hash=digest(feedback),
        note='All bins included. Null maps are in the full artifact; nll_null = nll + delta_q/2 before rounding. Do not test tight tolerances on this rounded view.')
    return out


def latest_feedback(memory, out, metric='q'):
    """Load only trusted, hashed result artifacts; the provider cannot read paths."""
    from .search_objective import value
    available=[r for r in memory if (r.get('best') or {}).get('fit_feedback_ref') and value(r['best'],metric) is not None]
    if not available:return None
    last=max(r['round'] for r in available)
    row=max((r for r in available if r['round']==last),key=lambda r:r['best'][metric])
    ref=row['best']['fit_feedback_ref'];path=Path(out)/ref['path']
    if path.resolve().parent!=(Path(out)/'work/physics').resolve() or len(path.stem)!=64:
        raise ValueError('Untrusted feedback artifact path')
    raw=json.loads(path.read_text())['value']['fit_feedback']
    if digest(raw)!=ref['hash']:raise ValueError('Changed feedback artifact')
    view=provider_view(raw)
    if row.get('sm_choice'):view['background_scenario']=row['sm_choice']['scenario']
    view['selection']=dict(round=last,candidate_id=row['candidate_id'],family=row['family'],
        metric=metric,rule='Best '+metric+' scored candidate from the most recent round with a scored result; not necessarily historical best',
        full_precision_artifact=ref['path'])
    return view


def residual_hint(context):
    """Bounded mock heuristic, not a fitted inverse map or a learned policy."""
    diag=context.get('fit_diagnostics') or {}
    science=next((s for s in diag.get('samples',[]) if s['name']=='science'),None)
    if science is None:return 0.
    shape=science['shape'];r=np.array([v if v is not None else 0. for v in science['residual']]).reshape(shape)
    # Deliberately exploratory: sign of a high-minus-low S1 residual moment.
    moment=float(np.sum(r*np.linspace(-1,1,shape[0])[:,None]))
    return float(.025*np.tanh(moment))
