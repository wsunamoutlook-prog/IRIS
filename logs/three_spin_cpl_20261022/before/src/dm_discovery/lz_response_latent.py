"""Deterministic NEST-informed non-Gaussian response, still an approximate recast.

Keep the skewed recombination distribution in linear photon/electron space.
Fano/ion-partition fluctuations and detector smearing are Gaussian approximations;
their separate validation uses exact pinned GetQuanta + binomial detector MC.
This is not the collaboration's position-dependent detector or calibration PDF.
"""
from pathlib import Path
import csv
import hashlib
import json
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import ndtr,logsumexp
from .lz_2d_approx import gaussian_bins

VERSION='lz-latent-recombination-response-0.1.0'
FIELDS=('photons','electrons','ions','q_var','i_var','cov_qi','rec_var','skew')

def skew_quadrature(alpha,suborder=6,panel_width=.125):
    """Positive quadrature of 2 phi(z) Phi(alpha*z) on [-12,12].

    Missing probability <=4 Phi(-12), <8e-33. This integrates the probability
    law, including its far tail; it does not sample or fit the science event.
    """
    if (not np.isfinite(alpha) or abs(alpha)>10 or suborder not in (4,6,8)
        or panel_width not in (1.,.5,.25,.125,.0625)):
        raise ValueError('Skew quadrature domain')
    q,w=leggauss(suborder)
    panels=np.arange(-12.,12.,panel_width)
    z=(panels[:,None]+panel_width/2+q[None,:]*panel_width/2).ravel()
    weights=(np.broadcast_to(w*panel_width/2,(len(panels),suborder))).ravel()
    weights*=2*np.exp(-z*z/2)/np.sqrt(2*np.pi)*ndtr(alpha*z)
    if abs(weights.sum()-1)>2e-8:raise ArithmeticError('Unresolved recombination quadrature')
    # No fitted normalization or probability floor.
    delta=alpha/np.sqrt(1+alpha*alpha)
    return (z-delta*np.sqrt(2/np.pi))/np.sqrt(1-2*delta*delta/np.pi),weights

def detector_components(row,*,g1=.110,g2=34.5,width=1.,suborder=6,skew=True,panel_width=.125):
    """Conditional linear-S1/S2 Gaussian mixture for one true energy.

    Ne is bounded to [0,Ni] exactly as in pinned NEST GetQuanta (a declared
    latent quanta operation, never clipping a negative predicted rate).
    Mean Ni and recombination variance replace their event-specific values;
    this is a testable approximation, not the exact NEST distribution.
    """
    pht,el,ions,vq,vi,cqi,vr,alpha=np.asarray(row,float)
    if (not np.isfinite(row).all() or min(pht,el,ions,vq,vi,vr)<=0
        or not 0<el/ions<1 or not .5<=width<=3 or not .08<=g1<=.14 or not 25<=g2<=45):
        raise ValueError('Nonphysical latent response parameters')
    z,weights=skew_quadrature(alpha if skew else 0.,suborder,panel_width)
    ne=np.clip(el+np.sqrt(vr)*width*z,0,ions)
    ph=pht+el-ne
    if np.any(ph<0):raise ArithmeticError('Negative latent photon count')
    survival=el/ions
    ve=survival**2*vi;ceq=survival*cqi
    vp=vq+ve-2*ceq;covpe=ceq-ve
    residual=np.array([[vp,covpe],[covpe,ve]])
    if np.linalg.eigvalsh(residual).min()<-1e-10:raise ArithmeticError('Invalid residual quanta covariance')
    dpe=.214;spe=.338;extraction=.70;se=.35
    # Compound-binomial DPE variance was absent from the old moment proxy.
    vx=g1*g1*vp+g1*ph*((1-g1)+dpe*(1-dpe)/(1+dpe)**2+spe**2/(1+dpe))
    vy=g2*g2*(ve+ne*((1-extraction)/extraction+se*se/extraction))
    cov=np.zeros((len(z),2,2));cov[:,0,0]=vx;cov[:,1,1]=vy
    cov[:,0,1]=cov[:,1,0]=g1*g2*covpe
    return np.c_[g1*ph,g2*ne],cov,weights

class LatentResponse:
    def __init__(self,directory,*,legacy=None,latent_kinds=('ER','NR'),skew=True,suborder=6,panel_width=.125):
        self.directory=Path(directory);path=self.directory/'latents.csv'
        self.manifest=json.loads((self.directory/'manifest.json').read_text())
        self.file_sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        if self.file_sha256!=self.manifest['latents_sha256']:raise ValueError('Latent response hash mismatch')
        self.legacy=legacy;self.latent_kinds=tuple(latent_kinds);self.skew=skew;self.suborder=suborder
        self.panel_width=panel_width
        skew_quadrature(0.,suborder,panel_width)  # validate the numerical card
        if not set(self.latent_kinds)<= {'ER','NR'} or not self.latent_kinds:raise ValueError('Response kinds')
        if legacy is None and set(self.latent_kinds)!= {'ER','NR'}:raise ValueError('Missing declared legacy branch')
        card=dict(latents=self.file_sha256,legacy=legacy.sha256 if legacy else None,
                  latent_kinds=self.latent_kinds,skew=skew,suborder=suborder,panel_width=panel_width,version=VERSION)
        self.sha256=hashlib.sha256(json.dumps(card,sort_keys=True).encode()).hexdigest()
        self.manifest=self.manifest|{'response_card':card,'response_hash':self.sha256}
        self.assumptions=(
            f'Latent skew recombination for {self.latent_kinds}; linear S1/S2 integration; '+
            'Gaussian residual quanta and detector smearing validated only against the declared NEST proxy.',
            'Old WS2024 NR fluctuation parameters and ER skewness defaults are not a released 2026 calibration.',
            'DPE=.214, SPE fractional width=.338, extraction=.70, SE width=.35 are declared detector assumptions.',
            'No full position/time maps, raw-S2 cut, trigger or EC-specific response.',
        )
        self.data={};self.cache={};self.kernel_evaluations=0
        with path.open() as f:rows=list(csv.DictReader(f))
        for kind in ('ER','NR'):
            a=np.array([[float(r[k]) for k in ('energy_keV',)+FIELDS] for r in rows if r['kind']==kind])
            if len(a)<2 or not np.isfinite(a).all() or np.any(np.diff(a[:,0])<=0):raise ValueError('Invalid latent grid')
            self.data[kind]=a

    def parameters(self,kind,energy):
        energy=np.atleast_1d(np.asarray(energy,float));a=self.data[kind]
        if (energy.ndim!=1 or not np.isfinite(energy).all() or np.any(energy<a[0,0])
            or np.any(energy>a[-1,0])):raise ValueError('No undeclared latent extrapolation')
        return np.array([np.interp(energy,a[:,0],a[:,j]) for j in range(1,a.shape[1])]).T

    def kernel(self,kind,energy,x_edges,y_edges,*,width=1.,order=12,g1=.110,g2=34.5,logarithmic=False):
        if kind not in self.latent_kinds:
            return self.legacy.kernel(kind,energy,x_edges,y_edges,width=width,order=order,g1=g1,g2=g2,logarithmic=logarithmic)
        energy=np.asarray(energy,float);x=np.asarray(x_edges,float);y=np.asarray(y_edges,float)
        key=(kind,energy.tobytes(),x.tobytes(),y.tobytes(),width,order,g1,g2)
        if key not in self.cache:
            rows=self.parameters(kind,energy);result=[]
            for row in rows:
                mean,cov,w=detector_components(row,g1=g1,g2=g2,width=width,suborder=self.suborder,
                                             skew=self.skew,panel_width=self.panel_width)
                # Transform the integration boundaries exactly. Do not
                # approximate log(S2) by a Gaussian based on two moments.
                bins=gaussian_bins(mean,cov,x,10**y,order,logarithmic=True)
                with np.errstate(divide='ignore'):lw=np.log(w)
                result.append(logsumexp(bins+lw[:,None,None],axis=0))
            self.cache[key]=np.asarray(result);self.kernel_evaluations+=1
        value=self.cache[key]
        return value.copy() if logarithmic else np.exp(value)

    def band_cdf(self,kind,x,log_s2,*,step=.5,g1=.110,g2=34.5,energy_max=None):
        """Declared flat-energy band at fixed S1, without an ROI condition.

        No ROI conditioning: that would change the definition of the band.
        Default endpoints 1--200 keV ER and 1--330 keV NR are assumptions.
        A CDF-equivalent normal z is not automatically the paper's band sigma.
        """
        if kind not in self.latent_kinds:raise ValueError('Band diagnostic requires the latent branch')
        upper=energy_max if energy_max is not None else (200. if kind=='ER' else 330.)
        if step not in (.25,.5,1.,2.) or upper<=1:raise ValueError('Band integration domain')
        energies=np.r_[np.arange(1.,upper,step),upper]
        widths=np.empty(len(energies));widths[0]=(energies[1]-energies[0])/2
        widths[-1]=(energies[-1]-energies[-2])/2
        widths[1:-1]=(energies[2:]-energies[:-2])/2
        numer=[];denom=[]
        for i,row in enumerate(self.parameters(kind,energies)):
            mean,cov,w=detector_components(row,g1=g1,g2=g2,suborder=self.suborder,
                                         skew=self.skew,panel_width=self.panel_width)
            dx=x-mean[:,0];vx=cov[:,0,0]
            weights=w*np.exp(-dx*dx/(2*vx))/np.sqrt(2*np.pi*vx)
            weights*=widths[i]
            cy=mean[:,1]+cov[:,1,0]/vx*dx
            sy=np.sqrt(cov[:,1,1]-cov[:,1,0]**2/vx)
            numer.append(np.dot(weights,ndtr((10**log_s2-cy)/sy)));denom.append(weights.sum())
        if sum(denom)<=0:raise ArithmeticError('Unresolved flat-energy band')
        return float(sum(numer)/sum(denom))
