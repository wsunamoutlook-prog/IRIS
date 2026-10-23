"""Conditional LZ 2-D recast, not the collaboration's detector/background model.

ER S1 spectra are nuisance parameters learned JOINTLY in the likelihood. They
are never fitted to science data and reused as independent calibration. Missing
rare-background shapes are declared scenarios, not inferred official inputs.
"""
from pathlib import Path
import csv
import hashlib
import json
import numpy as np
from scipy.special import ndtr, ndtri, log_ndtr, logsumexp
from numpy.polynomial.legendre import leggauss

from .experiment_likelihood import ExperimentSpec
from .lz_experiment import observed_bins, SAMPLES
from .lz_recast import o1_research_rate
from .schemas import Halo
from .physics import XE_A,XE_NUCLEAR_GEV,XE_MASS_FRACTIONS,helm_squared

VERSION='lz-2d-conditional-recast-0.1.1'
X_EDGES=np.array([3,20,40,60,80,100,125,150,175,200,250,300,350,400,450,500,550,600.])
Y_EDGES=np.linspace(2.75,4.15,57)
SCENARIOS={
    'nominal':{},
    'er_width_0p8':{'er_width':.8},
    'er_width_1p2':{'er_width':1.2},
    'er_broad_tail_1pct':{'er_tail_fraction':.01},
    'rare_shapes_broad':{'ac_scale':150.,'mssi_scale':350.},
    'neutron_hard':{'neutron_scale':200.},
    'atmospheric_hard':{'atmo_index':1.},
    'mssi_rate_x10_stress':{'mssi_rate_scale':10.},
    'combined_stress':{'er_tail_fraction':.01,'ac_scale':150.,'mssi_scale':350.,
                       'neutron_scale':200.,'mssi_rate_scale':10.},
}

def cdf_difference(lo,hi):
    """Stable normal interval probabilities; no arbitrary PDF floor."""
    lo,hi=np.broadcast_arrays(lo,hi)
    if np.any(lo>hi):raise ValueError('Reversed interval')
    return np.where(lo>0,ndtr(-lo)-ndtr(-hi),ndtr(hi)-ndtr(lo))

def log_cdf_difference(lo,hi):
    lo,hi=np.broadcast_arrays(lo,hi)
    if np.any(lo>hi):raise ValueError('Reversed interval')
    a=np.where(lo>0,-lo,hi);b=np.where(lo>0,-hi,lo)
    la=log_ndtr(a);lb=log_ndtr(b)
    with np.errstate(divide='ignore',invalid='raise'):
        return la+np.log(-np.expm1(lb-la))

def gaussian_bins(mean,cov,x_edges,y_edges,order=24,*,logarithmic=False):
    """Deterministic bivariate Gaussian bin integral via conditional quadrature.

    Central intervals restrict |standardized S1|<=10 (absolute tail <1.6e-23).
    Far-tail intervals are integrated in log space around their nearest endpoint,
    retaining at least 40 exponential decay lengths. This also supports a
    conditional in-ROI shape when its unconditional probability underflows.
    Arrays are (energy, x bin, y bin). All ROI losses remain losses.
    """
    mean=np.asarray(mean,float);cov=np.asarray(cov,float)
    x=np.asarray(x_edges,float);y=np.asarray(y_edges,float)
    if (mean.ndim!=2 or mean.shape[1]!=2 or cov.shape!=(len(mean),2,2)
        or not np.isfinite(mean).all() or not np.isfinite(cov).all()
        or not np.allclose(cov,cov.swapaxes(-1,-2),rtol=0,atol=1e-12)
        or np.any(np.diff(x)<=0) or np.any(np.diff(y)<=0) or not 8<=order<=96):
        raise ValueError('Invalid Gaussian/bin inputs')
    if np.any(np.linalg.eigvalsh(cov)<=0):raise ValueError('Covariance must be positive definite')
    sx=np.sqrt(cov[:,0,0]);reg=cov[:,1,0]/sx
    sy=np.sqrt(cov[:,1,1]-reg**2)
    nodes,weights=leggauss(order);out=np.full((len(mean),len(x)-1,len(y)-1),-np.inf)
    for j,(a,b) in enumerate(zip(x[:-1],x[1:])):
        rawlo=(a-mean[:,0])/sx;rawhi=(b-mean[:,0])/sx
        lo=np.maximum(rawlo,-10);hi=np.minimum(rawhi,10)
        left=rawhi<=-10;right=rawlo>=10
        lo[left]=np.maximum(rawlo[left],rawhi[left]-np.maximum(2.,40/abs(rawhi[left])))
        hi[left]=rawhi[left]
        lo[right]=rawlo[right]
        hi[right]=np.minimum(rawhi[right],rawlo[right]+np.maximum(2.,40/rawlo[right]))
        use=hi>lo
        if not np.any(use):continue
        z=(lo[use,None]+hi[use,None])/2+(hi[use,None]-lo[use,None])*nodes/2
        cm=mean[use,1,None]+reg[use,None]*z
        lower=(y[:-1]-cm[:,:,None])/sy[use,None,None]
        upper=(y[1:]-cm[:,:,None])/sy[use,None,None]
        lw=-z*z/2-.5*np.log(2*np.pi)+np.log(weights)+np.log((hi[use,None]-lo[use,None])/2)
        out[use,j,:]=logsumexp(lw[:,:,None]+log_cdf_difference(lower,upper),axis=1)
    if np.any(np.isnan(out)) or np.any(logsumexp(out,axis=(1,2))>np.log1p(1e-8)):
        raise ArithmeticError('Invalid probability integral')
    return out if logarithmic else np.exp(out)

class MomentResponse:
    def __init__(self,directory):
        directory=Path(directory);path=directory/'moments.csv'
        self.manifest=json.loads((directory/'manifest.json').read_text())
        self.sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        if self.sha256!=self.manifest['moments_sha256']:raise ValueError('Response hash mismatch')
        self.rows=list(csv.DictReader(path.open()))
        self.data={}
        for kind in ('ER','NR'):
            rows=[r for r in self.rows if r['kind']==kind]
            a=np.array([[float(r[k]) for k in ['energy_keV','photons','electrons',
                'var_photons','var_electrons','cov_photons_electrons']] for r in rows])
            if not len(a) or not np.isfinite(a).all() or np.any(np.diff(a[:,0])<=0):
                raise ValueError('Invalid response grid')
            self.data[kind]=a

    def distribution(self,kind,energy,*,width=1.,g1=.110,g2=34.5):
        energy=np.asarray(energy,float);a=self.data[kind]
        if (energy.ndim!=1 or not np.isfinite(energy).all() or np.any(energy<a[0,0])
            or np.any(energy>a[-1,0]) or not .5<=width<=3 or not .08<=g1<=.14 or not 25<=g2<=45):
            raise ValueError('No undeclared response extrapolation')
        ph,el,vp,ve,ce=[np.interp(energy,a[:,0],a[:,i]) for i in range(1,6)]
        # Explicit detector proxy: binomial photon detection plus single-phe
        # resolution; effective electron survival 0.70 and SE fractional SD .35.
        # These are not the full 2026 maps, trigger or event selections.
        vx=g1*g1*vp+g1*(1-g1)*ph+g1*ph*.338**2/(1+.214)
        velec=ve+el*((1-.70)/.70+.35**2/.70)
        logvar=np.log1p(velec/el**2)
        mean=np.c_[g1*ph,np.log10(g2*el)-logvar/(2*np.log(10))]
        cov=np.zeros((len(energy),2,2));cov[:,0,0]=vx
        cov[:,1,1]=logvar/np.log(10)**2
        cov[:,0,1]=cov[:,1,0]=g1*ce/(el*np.log(10))
        # Preserve S1 marginal; scale y fluctuations and covariance together.
        cov[:,1,1]*=width**2;cov[:,0,1]*=width;cov[:,1,0]*=width
        return mean,cov

    def kernel(self,kind,energy,x_edges,y_edges,*,width=1.,order=24,g1=.110,g2=34.5,logarithmic=False):
        mean,cov=self.distribution(kind,energy,width=width,g1=g1,g2=g2)
        return gaussian_bins(mean,cov,x_edges,y_edges,order,logarithmic=logarithmic)

def normalize_template(a):
    a=np.asarray(a,float)
    if not np.isfinite(a).all() or np.any(a<0) or a.sum()<=0:
        raise ValueError('Empty/nonphysical template; no clipping')
    return a/a.sum()

def exponential_bins(edges,scale):
    edges=np.asarray(edges,float)
    if not np.isfinite(scale) or scale<=0:raise ValueError('Positive scale')
    return normalize_template(np.exp(-(edges[:-1]-edges[0])/scale)*(-np.expm1(-np.diff(edges)/scale)))

def cevns_recoil_shape(energy,index=2.):
    """Conditional atmospheric CEvNS shape; unknown flux is a declared family.

    dσ/dER proportional to mA Qw² F² (1-mA ER/(2 Eν²)); flux proportional
    to Eν^-index on 5--1000 MeV. Paper total 0.11 counts fixes normalization
    separately. This is NOT the collaboration's atmospheric flux calculation.
    Spin-dependent neutrino response and inelastic nuclear channels omitted.
    """
    energy=np.asarray(energy,float)
    if np.any(energy<=0) or not np.isfinite(energy).all() or not 1<=index<=3:
        raise ValueError('CEvNS shape domain')
    result=np.zeros_like(energy);upper=1.
    for A,ma,f in zip(XE_A,XE_NUCLEAR_GEV,XE_MASS_FRACTIONS):
        er=energy*1e-6;k=ma*er/2
        lo=np.maximum(np.sqrt(k),.005)
        if np.any(lo>=upper):raise ValueError('Flux support exceeded')
        integral=np.log(upper/lo) if index==1 else (lo**(1-index)-upper**(1-index))/(index-1)
        integral-=k*(lo**(-index-1)-upper**(-index-1))/(index+1)
        weak=(A-54)-(1-4*.23857)*54
        result+=f*weak**2*helm_squared(np.sqrt(2*ma*er),A)*integral
    if np.any(result<0) or not np.isfinite(result).all():raise ArithmeticError('Invalid CEvNS spectrum')
    return result

def anchor_efficiency(energy,high_width=10.):
    """Phenomenological science efficiency using TEXTUAL published anchors.

    .5 at 5.4/269.9 keV and .96 plateau are INPUTS, not independent validation.
    Turn-on width 1 keV and upper width 5/10/20 keV are explicit assumptions.
    This describes acceptance separately from the conditional in-ROI shape.
    """
    e=np.asarray(energy,float)
    if not np.isfinite(e).all() or np.any(e<=0) or high_width not in (5.,10.,20.):
        raise ValueError('Efficiency scenario domain')
    z=ndtri(.5/.96)
    return .96*ndtr(e-(5.4-z))*ndtr((269.9+high_width*z-e)/high_width)

def apply_anchor_efficiency(kernel,energy,high_width=10.,*,logarithmic=False):
    """Keep a conditional in-ROI Gaussian shape, set independent acceptance.

    Never invent a shape when none is numerically resolved. Unresolved
    probability <=1e-22 per true-energy row is explicitly bounded and returned;
    it is not an arbitrary negative-rate clipping or an unknown efficiency zero.
    """
    kernel=np.asarray(kernel,float);eff=anchor_efficiency(energy,high_width)
    if logarithmic:
        if np.isnan(kernel).any() or np.isposinf(kernel).any():raise ValueError('Invalid log probability')
        total=logsumexp(kernel,axis=(1,2))
        if not np.isfinite(total).all():raise ArithmeticError('Unresolved conditional response')
        return np.exp(kernel-total[:,None,None])*eff[:,None,None],0.
    p=kernel.sum(axis=(1,2))
    missing=(p==0)
    if np.any(missing & (eff>1e-22)):raise ArithmeticError('Unresolved conditional response')
    out=np.zeros_like(kernel);out[~missing]=kernel[~missing]*(eff[~missing]/p[~missing])[:,None,None]
    return out,float(eff[missing].max(initial=0))

def templates(response,*,delta=300.,mass=1000.,scenario='nominal',x_edges=X_EDGES,
              y_edges=Y_EDGES,order=24,energy_step=1.,nr_width=1.,g1=.110,g2=34.5,
              efficiency_model='roi_only',high_efficiency_width=10.):
    if scenario not in SCENARIOS or mass!=1000 or delta not in (0.,200.,250.,300.,350.):
        raise ValueError('Only declared fixed-model benchmarks; not a theory search')
    if energy_step not in (.5,1.,2.):raise ValueError('Undeclared integration grid')
    if efficiency_model not in ('roi_only','published_anchors'):raise ValueError('Unknown efficiency model')
    settings=SCENARIOS[scenario];x_edges=np.asarray(x_edges);y_edges=np.asarray(y_edges)
    # 1--700 keV conditional response domain; >330 keV model extrapolation
    # recorded in the selected prediction, not silently certified.
    er_energy=np.arange(1.,200.+energy_step/4,energy_step/2)
    nr_energy=np.arange(1.,700.+energy_step/2,energy_step)
    ker=response.kernel('ER',er_energy,x_edges,y_edges,order=order,
                        width=settings.get('er_width',1.),g1=g1,g2=g2)
    tail=settings.get('er_tail_fraction',0.)
    if tail:
        ker=(1-tail)*ker+tail*response.kernel('ER',er_energy,x_edges,y_edges,order=order,width=3.,g1=g1,g2=g2)
    # Flat-energy ER calibration distribution; local S1 yields float jointly.
    er=ker.sum(axis=0)
    nr=response.kernel('NR',nr_energy,x_edges,y_edges,order=order,width=nr_width,g1=g1,g2=g2,
                       logarithmic=efficiency_model=='published_anchors')
    unresolved_efficiency_bound=0.
    if efficiency_model=='published_anchors':
        nr,unresolved_efficiency_bound=apply_anchor_efficiency(nr,nr_energy,high_efficiency_width,logarithmic=True)
    else:nr*=.96  # science survival convention, before the declared sample ratios
    cp=np.sqrt(.01)/246.**2  # paper Eq.(6): lambda=(c1^s*v_H^2)^2
    rate=o1_research_rate(nr_energy,mass,delta,cp,cp,Halo())
    weights=np.ones(len(nr_energy))*energy_step;weights[[0,-1]]*=.5
    contribution=rate*weights
    signal=np.einsum('e,eij->ij',contribution,nr)*(220*4710)
    extrapolated=np.einsum('e,eij->ij',contribution*(nr_energy>330),nr).sum()
    total_raw=(contribution[:,None,None]*nr).sum()
    shape_signal=normalize_template(signal)
    neutron=normalize_template(np.einsum('e,eij->ij',np.exp(-nr_energy/settings.get('neutron_scale',70.))*weights,nr))
    atmo=normalize_template(np.einsum('e,eij->ij',cevns_recoil_shape(nr_energy,settings.get('atmo_index',2.))*weights,nr))
    solar=normalize_template(np.einsum('e,eij->ij',np.exp(-nr_energy/1.)*weights,nr))
    ac=np.outer(exponential_bins(x_edges,settings.get('ac_scale',40.)),exponential_bins(y_edges,.25))
    # Charge-dead second scatter: translate ER S1 by positive exponential shifts.
    # Fully declared surrogate; no simulation-based MSSI shape is asserted.
    centers=(x_edges[:-1]+x_edges[1:])/2
    mssi=np.zeros_like(er);scale=settings.get('mssi_scale',150.)
    for j,c in enumerate(centers):
        lo=np.maximum(x_edges[:-1]-c,0);hi=np.maximum(x_edges[1:]-c,0)
        transfer=np.exp(-lo/scale)*(-np.expm1(-(hi-lo)/scale))
        mssi+=transfer[:,None]*er[j][None,:]
    mssi=normalize_template(mssi)
    integrand=contribution*nr.sum(axis=(1,2))
    return dict(signal=shape_signal,er=er,neutron=neutron,atmo=atmo,solar=solar,ac=ac,mssi=mssi,
        x_edges=x_edges,y_edges=y_edges,scenario=scenario,settings=settings,
        efficiency_model=efficiency_model,high_efficiency_width=high_efficiency_width,
        unresolved_efficiency_per_energy_bound=unresolved_efficiency_bound,
        selected_signal_at_lambda_0p01=float(signal.sum()),
        selected_extrapolated_nr_fraction=float(extrapolated/total_raw),
        selected_last_20keV_fraction=float(integrand[nr_energy>=680].sum()/integrand.sum()),
        nr_energy=nr_energy,nr_efficiency=nr.sum(axis=(1,2)),
        raw_signal=signal,er_energy=er_energy,
        response_hash=response.sha256,
        response_assumptions=getattr(response,'assumptions',None))

ASSUMPTIONS=(
    'Not official LZ likelihood; conditional 2D approximate recast.',
    'NEST quanta moments with paper means/ER omega; old WS2024 NR widths are unvalidated proxies.',
    'Moment-matched bivariate Gaussian detector response; no full maps/raw-S2 selection/trigger model.',
    'NR response above 330 keV extrapolated and reported; response integrated 1--700 keV only.',
    '0.96 non-ROI science survival includes science-veto survival by convention; raw S2>645 not reconstructed.',
    'O1 natural-Xe Helm/static SHM, not official DMFormFactor-v6/exposure-weighted halo.',
    'ER conditional logS2 shape from flat-energy calibration proxy; each S1-bin yield is a joint nuisance.',
    'Science ER and delayed ER share accidental-veto ratios; prompt ER spectrum floats independently.',
    'Published separate ER rate priors are deliberately not imposed on these aggregate nuisance spectra.',
    'AC, MSSI, neutron and neutrino spectral shapes are specified assumptions, not released templates.',
    'Atmospheric shape uses coherent Helm suppression and a conditional 5--1000 MeV power-law flux.',
    'Rare-background total Gaussian constraints use paper PREFIT expectations once; correlations assumed zero.',
    'Signal normalization parameter is selected science yield, converted to coupling only conditionally.',
    'No official limit/significance is fitted or used as a constraint; local/global p-values uncalibrated.',
)

def make_spec(data,t,background,er_partition_edges=None):
    """Compile conditional templates into the existing shared-nuisance engine."""
    samples=observed_bins(data,x_edges=t['x_edges'],y_edges=t['y_edges'])
    nx,ny=t['er'].shape;params=[];components=[];aux=[];means=[];sigmas=[]
    def param(name,initial,upper,role='background'):
        params.append(dict(name=name,lower=0,upper=upper,initial=initial,role=role))
    def component(name,shape,counts,norm=None,fractions=None):
        components.append(dict(name=name,normalization=norm or name,
            expected_counts={s:(shape*counts[s]).ravel().tolist() for s in SAMPLES},
            source=VERSION+';conditional_template_scenario_'+t['scenario'],fractions=fractions or {}))
    ps=1-background['unrelated_prompt_probability']-background['unrelated_delayed_probability']
    ratios=dict(science=1.,prompt=background['unrelated_prompt_probability']/ps,
                delayed=background['unrelated_delayed_probability']/ps)
    param('signal_strength',1.,100.,'signal');component('signal',t['signal'],ratios,'signal_strength')
    # Starting values are fixed and data-independent. All ER shapes/yields
    # are inferred jointly, not reused as independent sideband measurements.
    partition=t['x_edges'] if er_partition_edges is None else np.asarray(er_partition_edges,float)
    if (partition[0]!=t['x_edges'][0] or partition[-1]!=t['x_edges'][-1]
        or np.any(np.diff(partition)<=0) or any(p not in t['x_edges'] for p in partition)):
        raise ValueError('ER nuisance partition must align with and cover observed bins')
    ng=len(partition)-1
    for j,(lo,hi) in enumerate(zip(partition[:-1],partition[1:])):
        group=(t['x_edges'][:-1]>=lo)&(t['x_edges'][1:]<=hi)
        shape=np.zeros((nx,ny));shape[group]=normalize_template(t['er'][group])
        name=f'er_science_{j}';param(name,1700./ng,3000.)
        component(name,shape,dict(science=1.,prompt=0.,delayed=ratios['delayed']))
        name=f'er_prompt_{j}';param(name,70./ng,300.)
        component(name,shape,dict(science=0.,prompt=1.,delayed=0.))
    rows={r['name']:r for r in background['components']}
    for name,key in [('accidentals','ac'),('MSSI','mssi'),('atmospheric_NR','atmo'),('solar_NR','solar')]:
        scale=t['settings'].get('mssi_rate_scale',1.) if name=='MSSI' else 1.
        row=rows[name];param(name,1.,30.)
        component(name,t[key],{s:scale*row['prefit_selected_counts'][s] for s in SAMPLES})
        aux.append(name);means.append(1.);sigmas.append(row['science_sigma']/row['prefit_selected_counts']['science'])
    param('neutron_total',.2,200.)
    pn=background['neutron_prompt_probability'];dn=background['neutron_delayed_probability']
    for name,value,sigma in [('lambda_PN',pn,background['neutron_prompt_sigma']),
                             ('lambda_DN',dn,background['neutron_delayed_sigma'])]:
        param(name,value,1.,'tagging');aux.append(name);means.append(value);sigmas.append(sigma)
    component('neutron',t['neutron'],dict(science=1.,prompt=1.,delayed=1.),'neutron_total',
              dict(science=dict(offset=1,coefficients={'lambda_PN':-1,'lambda_DN':-1}),
                   prompt=dict(offset=0,coefficients={'lambda_PN':1}),
                   delayed=dict(offset=0,coefficients={'lambda_DN':1})))
    assumptions=ASSUMPTIONS
    if t.get('response_assumptions'):
        assumptions=ASSUMPTIONS[:1]+tuple(t['response_assumptions'])+ASSUMPTIONS[3:]
    return ExperimentSpec.model_validate(dict(analysis_id=VERSION+'-'+t['scenario'],
        inference_tier='approximate_recast',observations_kind='real',representation='binned_s1_log10_s2',
        data_source_hash=data['archive_sha256'],samples=samples,parameters=params,components=components,
        auxiliary=dict(names=aux,observation=means,covariance=np.diag(np.square(sigmas)).tolist(),
                       independence='independent_of_event_samples'),
        sample_independence='conditionally_independent_disjoint_event_samples',
        count_convention='bin_integrated_counts_exposure_and_selection_applied_once',
        assumptions=assumptions+(f"Response identity: {t.get('response_hash','fixture')}",
            f"Efficiency model: {t.get('efficiency_model','fixture')}; anchors, if used, are calibration inputs, not validation.",)))
