"""Conditional EC/rare-background models, not released LZ component PDFs.

All particle amplitudes and NR kernels are supplied unchanged by the caller.
High-energy EC charge ratios, widths, and sideband-to-ROI transfers are explicit
scenario choices. The low-energy TIB measurement does not calibrate KK tails.
"""
import copy
import numpy as np
from scipy.special import xlogy
from .experiment_likelihood import ExperimentSpec
from .lz_2d_approx import gaussian_bins, normalize_template
from .lz_conditional import ER_COMPONENTS

VERSION = 'lz-ec-rare-conditional-1.0.0'


def tib_electrons(ions, coefficient):
    """Ne = Ni log(1+xi)/xi, xi=Ni*[alpha/(a^2 vd)]/4."""
    n, c = np.broadcast_arrays(np.asarray(ions, float), np.asarray(coefficient, float))
    if not np.isfinite(n).all() or not np.isfinite(c).all() or np.any(n <= 0) or np.any(c < 0):
        raise ValueError('Positive ions and nonnegative finite TIB coefficient required')
    xi = n*c/4
    ratio = np.divide(np.log1p(xi), xi, out=np.ones_like(xi), where=xi != 0)
    return n*ratio


def ec_distribution(response, energy, charge_ratio, *, width=1., g1=.110, g2=34.5):
    """Moment proxy with eventwise charge-to-light transfer preserving Nq.

    (Ng,Ne) -> (Ng+(1-r)Ne,r Ne). Quanta covariance is transformed by the
    same linear map. Detector smearing follows the frozen MomentResponse
    convention, including its known limitations. Width scales the conditional
    log-S2 scatter; it is NOT a measured EC fluctuation uncertainty.
    """
    e = np.atleast_1d(np.asarray(energy, float)); r = np.broadcast_to(charge_ratio, e.shape)
    a = response.data['ER']
    if (not np.isfinite(e).all() or not np.isfinite(r).all() or np.any(e < a[0,0])
        or np.any(e > a[-1,0]) or np.any(r <= 0) or np.any(r > 1.1) or not 1 <= width <= 3):
        raise ValueError('EC response domain; no extrapolation or charge clipping')
    ph, el, vp, ve, ce = [np.interp(e, a[:,0], a[:,i]) for i in range(1,6)]
    photons = ph+(1-r)*el; electrons = r*el
    if np.any(photons <= 0): raise ValueError('Charge yield exceeds available total quanta')
    vp_new = vp+(1-r)**2*ve+2*(1-r)*ce
    ve_new = r*r*ve; ce_new = r*(ce+(1-r)*ve)
    vx = g1*g1*vp_new+g1*(1-g1)*photons+g1*photons*.338**2/(1+.214)
    velec = ve_new+electrons*((1-.70)/.70+.35**2/.70)
    logvar = np.log1p(velec/electrons**2)
    mean = np.c_[g1*photons, np.log10(g2*electrons)-logvar/(2*np.log(10))]
    cov = np.zeros((len(e),2,2)); cov[:,0,0] = vx
    cov[:,1,1] = logvar/np.log(10)**2*width**2
    cov[:,0,1] = cov[:,1,0] = g1*ce_new/(electrons*np.log(10))*width
    if np.any(np.linalg.eigvalsh(cov) <= 0):
        raise ArithmeticError('Nonpositive EC covariance')
    return mean, cov


def ec_templates(response, inputs, x, y, *, high_charge_ratio=.9, width=1.,
                 tail_fraction=0., order=48, energy_convention='paper2025'):
    """Mixture of listed decay branches BEFORE ROI normalization.

    Branch probabilities are physical pre-selection weights; equal additional
    non-ROI selection per branch is an assumption. Missing listed branches and
    unknown branch-dependent selection remain recorded in returned diagnostics.
    """
    if not 0 <= tail_fraction <= .01 or energy_convention not in ('paper2025','highenergy2026'):
        raise ValueError('Undeclared EC scenario')
    shapes = {}; diagnostics = {}
    for isotope in ('Xe124','I125'):
        rows = inputs['ec_lines'][isotope]; e = np.array([z['energy_keV'] for z in rows])
        if isotope == 'Xe124' and energy_convention == 'highenergy2026': e[0] = 64.3
        weights = np.array([z['branch_fraction'] for z in rows])
        if np.any(weights < 0) or not 0 < weights.sum() <= 1:
            raise ValueError('Invalid branch probabilities')
        ratios = np.full(len(e), high_charge_ratio)
        # Low-energy DEC predictions use the published Table 5 Ni and the
        # measured single-capture TIB parameter, NOT the science-fit LL yield.
        if isotope == 'Xe124':
            for j,z in enumerate(rows):
                if z['mode']=='LN': ratios[j]=.877  # declared single-L proxy, not measured DEC
                if 'tib_ions' in z:
                    beta_el = np.interp(e[j],response.data['ER'][:,0],response.data['ER'][:,2])
                    ratios[j] = float(tib_electrons(z['tib_ions'],z['tib_coefficient'])/beta_el)
        mean,cov = ec_distribution(response,e,ratios,width=width)
        kernel = gaussian_bins(mean,cov,x,y,order)
        if tail_fraction:
            m,c = ec_distribution(response,e,ratios,width=3.)
            kernel = (1-tail_fraction)*kernel+tail_fraction*gaussian_bins(m,c,x,y,order)
        raw = np.einsum('e,eij->ij',weights,kernel)
        shapes[isotope] = normalize_template(raw)
        diagnostics[isotope] = dict(energies_keV=e.tolist(),charge_ratios=ratios.tolist(),
            listed_branch_probability=float(weights.sum()), omitted_branch_probability=float(1-weights.sum()),
            branch_ROI_probability=kernel.sum((1,2)).tolist(),
            selected_branch_fractions=(weights*kernel.sum((1,2))/raw.sum()).tolist(),
            high_energy_charge_ratio_status='unmeasured conditional scenario',
            extra_selection='equal non-ROI selection for listed branches, unvalidated',
            tail_fraction=tail_fraction,width=width)
    return shapes,diagnostics


def _drop_aux(d, names):
    a=d['auxiliary']; keep=[i for i,n in enumerate(a['names']) if n not in names]
    a['names']=[a['names'][i] for i in keep];a['observation']=[a['observation'][i] for i in keep]
    a['covariance']=np.asarray(a['covariance'])[np.ix_(keep,keep)].tolist()


def _aux(d, name, mean, sigma):
    a=d['auxiliary']; n=len(a['names']); cov=np.zeros((n+1,n+1))
    cov[:n,:n]=a['covariance'];cov[n,n]=sigma**2
    a['names'].append(name);a['observation'].append(mean);a['covariance']=cov.tolist()


def _parameter(d,name,initial,upper=30.,role='background'):
    d['parameters'].append(dict(name=name,lower=0.,upper=upper,initial=initial,role=role))


def add_control_sample(d,name,counts):
    """Append disjoint count data; existing exclusive partitions get zero here."""
    d['samples'].append(dict(name=name,event_sample_id=name+'-2026',counts=list(counts),
                            selection_id=name,binning_id=name))
    for c in d['components']:
        c['expected_counts'][name]=[0.]*len(counts)
        if c['fractions']: c['fractions'][name]=dict(offset=0.,coefficients={})


def _component(d,name,norm,counts,fractions=None):
    d['components'].append(dict(name=name,normalization=norm,
        expected_counts={s['name']:np.asarray(counts.get(s['name'],np.zeros(len(s['counts'])))).tolist()
                         for s in d['samples']},fractions=fractions or {},source=VERSION))


def separated_ec_spec(spec, shapes, background):
    """Remove EC from the aggregate prior BEFORE adding individual EC rates."""
    d=copy.deepcopy(spec.model_dump(mode='json'))
    if d['linear_auxiliary'] is None or d['linear_auxiliary']['names'] != ['science_ER_total']:
        raise ValueError('Expected exactly one aggregate ER constraint')
    rows={r['name']:r for r in background['components']};remaining=set(ER_COMPONENTS)-set(shapes)
    d['linear_auxiliary']['observation']=[sum(rows[n]['prefit_selected_counts']['science'] for n in remaining)]
    d['linear_auxiliary']['covariance']=[[sum(rows[n]['science_sigma']**2 for n in remaining)]]
    d['linear_auxiliary']['names']=['residual_ER_total']
    for isotope,shape in shapes.items():
        row=rows[isotope];_parameter(d,isotope,1.)
        _component(d,isotope,isotope,{s:np.asarray(shape).ravel()*v for s,v in row['prefit_selected_counts'].items()})
        _aux(d,isotope,1.,row['science_sigma']/row['prefit_selected_counts']['science'])
    d['assumptions'] += [
        'Xe124/I125 split from aggregate ER; residual ER and individual rate auxiliaries assumed independent.',
        'Residual ER still includes unresolved Kr83m, Xe125/127 and material spectra; group yields float jointly.',
        'EC high-energy charge ratios/widths and non-ROI branch selection are conditional assumptions, not calibration.',
        'Earlier science_ER_total assumption is superseded by residual_ER_total; no duplicate EC constraint.',
    ]
    d['analysis_id'] += '-EC'
    return ExperimentSpec.model_validate(d)


def rare_control_spec(spec, inputs, *, mode='published_rates', transfer_scale=1.,
                      free_control_contamination=False):
    """Upgrade MSSI tagging; optional REPLACEMENT AC and MSSI control counts.

    UDT is selected independently from physical-drift-time science samples.
    Its normalization estimate is not added as another Gaussian observation.
    MSSI Table S6 uses disjoint outer shells and HE sidebands; the inner WS ROI
    is excluded. Shared Wall/RFR scales across regions are declared transfer
    assumptions. The inconsistent S6 vs S1 prompt predictions are not equated.
    """
    if mode not in ('published_rates','control_replacement') or transfer_scale not in (.5,1.,2.):
        raise ValueError('Unknown rare-control scenario')
    d=copy.deepcopy(spec.model_dump(mode='json'))
    old=next(c for c in d['components'] if c['name']=='MSSI')
    shapes={s:normalize_template(v) for s,v in old['expected_counts'].items()}
    d['components']=[c for c in d['components'] if c['name']!='MSSI']
    d['parameters']=[p for p in d['parameters'] if p['name']!='MSSI']
    _drop_aux(d,{'MSSI'} | ({'accidentals'} if mode=='control_replacement' else set()))
    _parameter(d,'MSSI_tag',.94,1.,'tagging');_aux(d,'MSSI_tag',.94,.02)
    delayed=inputs['mssi']['unrelated_delayed_probability']
    # A single exclusive partition applied ONCE. Central ROI rate is preserved;
    # prompt total differs slightly from rounded S1 and is reported explicitly.
    fractions={s:dict(offset=0.,coefficients={}) for s in shapes}
    fractions['science']=dict(offset=1-delayed,coefficients={'MSSI_tag':-(1-delayed)})
    fractions['prompt']=dict(offset=0.,coefficients={'MSSI_tag':1.})
    fractions['delayed']=dict(offset=delayed,coefficients={'MSSI_tag':-delayed})
    for kind,science_rate in inputs['mssi']['science_roi_by_topology'].items():
        name='MSSI_'+kind;_parameter(d,name,1.)
        n=transfer_scale*science_rate/((1-.94)*(1-delayed))
        _component(d,name,name,{s:shape*n for s,shape in shapes.items()},copy.deepcopy(fractions))
    if mode=='published_rates':
        # One common rate constraint on the weighted scale; no artificial two
        # independent 100% measurements of the two topologies.
        a=d['linear_auxiliary']; weights=inputs['mssi']['science_roi_by_topology'];total=sum(weights.values())
        a['names'].append('MSSI_rate');a['observation'].append(1.)
        a['parameter_coefficients'].append({'MSSI_'+k:v/total for k,v in weights.items()})
        n=len(a['names']);cov=np.zeros((n,n));cov[:-1,:-1]=a['covariance'];cov[-1,-1]=1.
        a['covariance']=cov.tolist()
    else:
        add_control_sample(d,'AC_UDT',[inputs['ac']['observed_udt_after_cuts']])
        _component(d,'AC_UDT_count','accidentals',{'AC_UDT':[inputs['ac']['expected_udt_after_cuts']]})
        rows=inputs['mssi']['disjoint_controls']
        if any(z['region']=='WS_ROI' and z['volume']=='inner4p7' for z in rows):
            raise ValueError('Main analysis overlap in control table')
        add_control_sample(d,'MSSI_disjoint',[r['observed'] for r in rows])
        for kind in ('wall','rfr'):
            _component(d,'MSSI_control_'+kind,'MSSI_'+kind,
                       {'MSSI_disjoint':[r['expected'] if r['topology']==kind else 0. for r in rows]})
        if free_control_contamination:
            for j,row in enumerate(rows):
                name=f'control_other_{j}';_parameter(d,name,.1,30.)
                v=np.zeros(len(rows));v[j]=1.
                _component(d,name,name,{'MSSI_disjoint':v})
        d['assumptions'] += [
            'AC UDT count REPLACES published AC Gaussian rate; 2.4 prediction is a fixed conditional transfer, not another datum.',
            'MSSI disjoint counts REPLACE published MSSI rate; pure-MSSI controls assumed unless free contamination enabled.',
            'Wall/RFR normalization shared across HE/outer control regions and main ROI only conditionally; transfer covariance unavailable.',
            'S6 inner WS prompt total .19 disagrees with S1 .077 and is NOT used as a transfer calibration.',
        ]
    d['assumptions'] += [f'MSSI main-ROI transfer scale={transfer_scale}, no measured uncertainty assigned.',
                         'MSSI 94+/-2 percent tagging applies to main ROI only, never to HE control bins.']
    d['analysis_id'] += '-'+mode
    return ExperimentSpec.model_validate(d)


def masked_spec(spec, sample, keep):
    """Remove bins AND their expectations; never turn masked events into zeros."""
    d=copy.deepcopy(spec.model_dump(mode='json'));s=next(s for s in d['samples'] if s['name']==sample)
    k=np.asarray(keep)
    if k.dtype!=bool or k.shape!=(len(s['counts']),) or not np.any(k):raise ValueError('Invalid bin mask')
    s['counts']=np.asarray(s['counts'])[k].tolist();s['selection_id']+='-masked';s['binning_id']+='-masked'
    for c in d['components']:c['expected_counts'][sample]=np.asarray(c['expected_counts'][sample])[k].tolist()
    d['assumptions']+=['Known-event region masking is a diagnostic, not an independent blind analysis.']
    return ExperimentSpec.model_validate(d)
