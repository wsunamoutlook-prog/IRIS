"""Measurement-conditioned EC response; no arbitrary broad-tail component.

The finite nuisance model does not calibrate the distributional tail of KK/IC.
Source activity, geometrical ROI selection and unknown extra survival remain
separate. Ratios avoid adding the calibration g2 error twice. A shared gain
bank changes ER, NR and EC templates together; it is still a moment proxy.
"""
import numpy as np
from scipy.fft import dctn
from scipy.optimize import brentq, minimize, nnls
from scipy.special import gammaln, xlogy
from .lz_ec_background import tib_electrons, ec_distribution
from .lz_2d_approx import gaussian_bins
from .experiment_likelihood import ExperimentLikelihood
from .schemas import digest

VERSION = 'lz-ec-measured-response-1.0.1'


def tib_from_ratio(ratio, measurement):
    """Invert a measured single-shell mean; never extrapolate it to K/KK."""
    target = ratio*measurement['reference_beta_Qy']*measurement['energy_keV']
    ions = measurement['ions']
    if not 0 < target < ions:
        raise ValueError('Measured-ratio parameter outside physical TIB domain')
    return brentq(lambda c: float(tib_electrons(ions,c))-target, 0., 10., xtol=1e-14)


def source_decays(config, half_life=None):
    """All Xe124 decays in the FV exposure BEFORE ROI/extra selection."""
    c=config['Xe124']; t=c['half_life_1e22yr'] if half_life is None else half_life
    if not np.isfinite(t) or t<=0: raise ValueError('Positive half life required')
    return (c['exposure_kg_day']/365.25*1000/c['xenon_molar_mass_g']
            *6.02214076e23*c['abundance_number_fraction']*np.log(2)/(t*1e22))


def ratio_value(config, shell, z):
    r=config['charge_ratio_measurements'][shell]
    return r['mean']+np.hypot(r['stat'],r['other'])*z


def line_ratio(response, inputs, config, isotope, line, z=0., high_ratio=.9):
    if isotope!='Xe124': return high_ratio
    mode=line['mode']; e=line['energy_keV']
    if mode=='LN': return ratio_value(config,'L',z)
    if mode not in ('LL','LM','MM'): return high_ratio
    shell='M' if mode=='MM' else 'L'
    c=tib_from_ratio(ratio_value(config,shell,z),config['charge_ratio_measurements'][shell])
    beta=np.interp(e,response.data['ER'][:,0],response.data['ER'][:,2])
    return float(tib_electrons(line['tib_ions'],c)/beta)


def line_log_kernel(response, energy, ratio, x, y, gain_z=(0.,0.), order=48):
    """Bin probabilities, not conditionally renormalized selected shapes."""
    g1=.110+.002*gain_z[0];g2=34.5+1.1*gain_z[1]
    # Measured M-shell errors can exceed the old stress interface's r<=1.1
    # coordinate bound while still leaving physically positive photon counts.
    a=response.data['ER']
    if not a[0,0]<=energy<=a[-1,0] or not np.isfinite(ratio) or ratio<=0:
        raise ValueError('No undeclared EC energy/ratio extrapolation')
    ph,el,vp,ve,ce=[np.interp(energy,a[:,0],a[:,j]) for j in range(1,6)]
    photons=ph+(1-ratio)*el;electrons=ratio*el
    if photons<=0:raise ValueError('Charge exceeds available quanta')
    vp2=vp+(1-ratio)**2*ve+2*(1-ratio)*ce;ve2=ratio**2*ve
    ce2=ratio*(ce+(1-ratio)*ve)
    vx=g1*g1*vp2+g1*(1-g1)*photons+g1*photons*.338**2/(1+.214)
    velec=ve2+electrons*((1-.70)/.70+.35**2/.70);lv=np.log1p(velec/electrons**2)
    m=np.array([[g1*photons,np.log10(g2*electrons)-lv/(2*np.log(10))]])
    c=np.array([[[vx,g1*ce2/(electrons*np.log(10))],
                 [g1*ce2/(electrons*np.log(10)),lv/np.log(10)**2]]])
    return gaussian_bins(m,c,x,y,order,logarithmic=True)[0]


class LogTensor:
    """Positive log-probability Chebyshev interpolant on a declared box.

    No probability floor. Finite log probabilities remain finite coefficients;
    conversion to double probability may underflow, which is audited at output.
    Accuracy must be checked against the exact kernel away from interpolation nodes.
    """
    def __init__(self, values, dimensions, radius=4.):
        v=np.asarray(values,float);self.d=dimensions;self.radius=float(radius)
        if (not 1<=self.d<=3 or not np.isfinite(v).all()
            or any(v.shape[i]<3 for i in range(self.d)) or self.radius<=0):
            raise ValueError('Invalid log interpolation table')
        axes=tuple(range(self.d)); c=dctn(v,type=1,axes=axes)
        for axis in axes:
            n=v.shape[axis]-1;c/=n
            take=[slice(None)]*v.ndim;take[axis]=[0,-1];c[tuple(take)]*=.5
        self.coefficients=c
        self.derivatives=[np.polynomial.chebyshev.chebder(c,axis=i)/self.radius for i in axes]

    @classmethod
    def from_coefficients(cls,c,d,radius=4.):
        obj=object.__new__(cls);obj.coefficients=np.asarray(c);obj.d=d;obj.radius=radius
        obj.derivatives=[np.polynomial.chebyshev.chebder(obj.coefficients,axis=i)/radius for i in range(d)]
        return obj

    def _eval(self,c,z):
        for value in z:
            basis=np.polynomial.chebyshev.chebvander(value/self.radius,c.shape[0]-1)[0]
            c=np.tensordot(basis,c,axes=(0,0))
        return c

    def evaluate(self,z):
        z=np.asarray(z,float)
        if z.shape!=(self.d,) or not np.isfinite(z).all() or np.any(abs(z)>self.radius+1e-12):
            raise ValueError('No response-interpolant extrapolation')
        logp=self._eval(self.coefficients,z);v=np.exp(logp)
        grad=np.array([v*self._eval(c,z) for c in self.derivatives])
        return v,grad


def normalized(v,dv):
    total=v.sum()
    if total<=0 or not np.isfinite(total) or np.any(v<0):raise ValueError('Empty response')
    return v/total,(dv-(v/total)*dv.sum(axis=tuple(range(1,dv.ndim)),keepdims=True))/total


class MeasuredLikelihood:
    """Nonlinear response adapter around the existing count likelihood.

    Replaces only templates and explicitly removed auxiliaries. Uses exactly
    one Gaussian auxiliary per independent published quantity in each variant.
    `extra_survival` has no manufactured prior and is bounded by probability.
    """
    def __init__(self,spec,bank,inputs,config,candidate,*,source_constraint=True,
                 split_survival=False,correlation=0.,gain_correlation=0.,keep=None):
        self.base=ExperimentLikelihood(spec);self.spec=spec;self.bank=bank;self.inputs=inputs
        self.config=config;self.candidate=candidate;self.source_constraint=source_constraint
        self.split_survival=split_survival;self.keep=np.ones(len(self.base.counts),bool) if keep is None else np.asarray(keep,bool)
        if self.keep.shape!=self.base.counts.shape or not self.keep.any():raise ValueError('Invalid mask')
        extra=['gain1_z','gain2_z','L_z','M_z','IK_z','IL_z','IM_z']
        if source_constraint:extra+=['half_life_z','extra_survival']
        if split_survival:extra+=['low_survival']
        self.names=self.base.names+tuple(extra);self.index={n:i for i,n in enumerate(self.names)}
        self.n0=len(self.base.names);self.lower=np.r_[self.base.lower,[-4.]*len(extra)]
        self.upper=np.r_[self.base.upper,[4.]*len(extra)];self.initial=np.r_[self.base.initial,np.zeros(len(extra))]
        if source_constraint:
            # Xe124 normalization is a fixed compatibility slot, not another fitted source scale.
            j=self.index['extra_survival'];self.lower[j]=0.;self.upper[j]=1.;self.initial[j]=.85
        if split_survival:
            j=self.index['low_survival'];self.lower[j]=0.;self.upper[j]=1.;self.initial[j]=.85
        self.F=np.pad(self.base.F,((0,0),(0,len(extra))));self.offsets=self.base.offsets
        # Include the residual higher-shell fraction in the optimizer domain.
        # Independent measured K/L/M errors do not permit negative remainder.
        remainder=np.zeros(len(self.names))
        for n,error in zip(('IK_z','IL_z','IM_z'),config['I125']['errors']):
            remainder[self.index[n]]=-error
        self.F=np.vstack([self.F,remainder])
        self.offsets=np.r_[self.offsets,1-sum(config['I125']['fractions'])]
        self.counts=self.base.counts
        self.cov=np.eye(7+int(source_constraint))
        self.cov[0,1]=self.cov[1,0]=gain_correlation
        L=config['charge_ratio_measurements']['L'];M=config['charge_ratio_measurements']['M']
        r=correlation*L['other']*M['other']/np.hypot(L['stat'],L['other'])/np.hypot(M['stat'],M['other'])
        self.cov[2,3]=self.cov[3,2]=r
        if np.linalg.eigvalsh(self.cov).min()<=0:raise ValueError('Singular calibration covariance')
        self.precision=np.linalg.inv(self.cov)
        self.constraint_names=extra[:7]+(['half_life_z'] if source_constraint else [])
        self.cindices=np.array([self.index[n] for n in self.constraint_names])
        self.aux_constant=.5*(np.linalg.slogdet(self.cov)[1]+len(self.cov)*np.log(2*np.pi))
        self.ec_reference=self._ec(self.initial)[0]
        self.ec_reference_acceptance={n:v.sum() for n,v in self.ec_reference.items()}
        self.dataset_hash=self.base.dataset_hash
        self.likelihood_hash=digest(dict(base=self.base.likelihood_hash,candidate=candidate,
            bank=bank['hash'],source=source_constraint,split=split_survival,cov=self.cov.tolist(),keep=self.keep.tolist(),version=VERSION))

    def _ec(self,x):
        p=len(x);g=x[[self.index['gain1_z'],self.index['gain2_z']]];raw={};grad={}
        for isotope in ('Xe124','I125'):
            lines=self.bank['lines'][isotope];arrays=[];ders=[]
            for item in lines:
                shell=item.get('shell');zz=list(g)+([x[self.index[shell+'_z']]] if shell else [])
                v,d=item['tensor'].evaluate(zz);dd=np.zeros((p,)+v.shape)
                dd[self.index['gain1_z']]=d[0];dd[self.index['gain2_z']]=d[1]
                if shell:dd[self.index[shell+'_z']]=d[2]
                arrays.append(v);ders.append(dd)
            b=np.array([r['branch_fraction'] for r in self.inputs['ec_lines'][isotope]])
            db=np.zeros((len(b),p))
            if isotope=='I125':
                means=np.array(self.config['I125']['fractions']);sig=np.array(self.config['I125']['errors'])
                indices=[self.index[n] for n in ('IK_z','IL_z','IM_z')]
                b=means+sig*x[indices];b=np.r_[b,1-b.sum()];db=np.zeros((4,p))
                for j,i in enumerate(indices):db[j,i]=sig[j];db[-1,i]=-sig[j]
            if np.any(b<0) or b.sum()>1+1e-12:raise ValueError('Invalid capture fractions')
            v=np.array(arrays);dv=np.array(ders)
            raw[isotope]=np.einsum('b,bij->ij',b,v)
            grad[isotope]=np.einsum('b,bpij->pij',b,dv)+np.einsum('bp,bij->pij',db,v)
            if isotope=='Xe124' and self.split_survival:
                low=np.array([r['energy_keV']<11 for r in self.inputs['ec_lines'][isotope]])
                hi=~low;eh=x[self.index['extra_survival']];el=x[self.index['low_survival']]
                weights=b*np.where(low,el,eh)
                raw[isotope]=np.einsum('b,bij->ij',weights,v)
                grad[isotope]=np.einsum('b,bpij->pij',weights,dv)
                grad[isotope][self.index['extra_survival']]+=np.einsum('b,bij->ij',b*hi,v)
                grad[isotope][self.index['low_survival']]+=np.einsum('b,bij->ij',b*low,v)
        return raw,grad

    def prediction(self,x):
        p=len(x);g=x[[self.index['gain1_z'],self.index['gain2_z']]]
        values,dvalues=self.bank['ordinary'].evaluate(g)
        shapes={};dshapes={}
        for j,key in enumerate(self.bank['ordinary_keys']):
            v,d=normalized(values[j],dvalues[:,j]);dd=np.zeros((p,)+v.shape)
            dd[self.index['gain1_z']]=d[0];dd[self.index['gain2_z']]=d[1]
            shapes[key]=v;dshapes[key]=dd
        er=values[self.bank['ordinary_keys'].index('er')];der=dvalues[:,self.bank['ordinary_keys'].index('er')]
        for j in range(er.shape[0]):
            v,d=normalized(er[j],der[:,j]);dd=np.zeros((p,)+er.shape);a=np.zeros_like(er)
            a[j]=v;dd[self.index['gain1_z'],j]=d[0];dd[self.index['gain2_z'],j]=d[1]
            shapes['er_'+str(j)]=a;dshapes['er_'+str(j)]=dd
        raw,draw=self._ec(x)
        for isotope in raw:
            if isotope=='Xe124' and self.source_constraint:
                c=self.config['Xe124'];sigma=np.hypot(c['stat'],c['sys']);h=c['half_life_1e22yr']+sigma*x[self.index['half_life_z']]
                a=source_decays(self.config,h)
                s=x[self.index['extra_survival']] if not self.split_survival else 1.
                shapes[isotope]=raw[isotope]*a*s;dshapes[isotope]=draw[isotope]*a*s
                dshapes[isotope][self.index['half_life_z']]-=shapes[isotope]*sigma/h
                if not self.split_survival:dshapes[isotope][self.index['extra_survival']]+=raw[isotope]*a
            else:
                # Reference selected count fixes source*unmodeled survival ONCE;
                # acceptance then changes with all response and branch parameters.
                a=1/self.ec_reference_acceptance[isotope]
                shapes[isotope]=raw[isotope]*a;dshapes[isotope]=draw[isotope]*a
        mu=np.zeros_like(self.counts);jac=np.zeros((len(mu),p));components={}
        for c in self.spec.components:
            j=self.index[c.normalization];key=None
            if c.name=='signal':key=self.candidate
            elif c.name.startswith('er_'):key='er_'+c.name.rsplit('_',1)[1]
            elif c.name=='neutron':key='neutron'
            elif c.name=='atmospheric_NR':key='atmo'
            elif c.name=='solar_NR':key='solar'
            elif c.name in ('MSSI_wall','MSSI_rfr'):key='mssi'
            elif c.name in ('Xe124','I125'):key=c.name
            cv=np.zeros_like(mu)
            for sample in self.spec.samples:
                sl=self.base.slices[sample.name];old=np.asarray(c.expected_counts[sample.name]);v=old;dv=np.zeros((p,len(old)))
                if key and sample.name in ('science','prompt','delayed'):
                    scale=old.sum()
                    if key=='Xe124' and self.source_constraint:
                        science=sum(c.expected_counts['science']);scale/=science
                    v=shapes[key].ravel()*scale;dv=dshapes[key].reshape(p,-1)*scale
                f=c.fractions.get(sample.name);fraction=1.;df=np.zeros(p)
                if f:
                    fraction=f.offset
                    for name,w in f.coefficients.items():fraction+=w*x[self.index[name]];df[self.index[name]]=w
                cv[sl]=x[j]*fraction*v;mu[sl]+=cv[sl]
                jac[sl,j]+=fraction*v
                jac[sl]+=(x[j]*fraction*dv+x[j]*df[:,None]*v).T
            components[c.name]=cv
        return mu,jac,components

    def _compute(self,x):
        mu,jac,_=self.prediction(x);b=self.base;z=x[self.cindices]
        residual=x[b.aux_indices]-b.aux_observation
        aux=float(residual@b.aux_precision@residual/2+b.aux_constant)
        lr=b.linear_A@x[:self.n0]-b.linear_observation
        aux+=float(lr@b.linear_precision@lr/2+b.linear_constant)
        aux+=float(z@self.precision@z/2+self.aux_constant)
        grad=np.zeros(len(x));grad[b.aux_indices]+=b.aux_precision@residual
        grad[:self.n0]+=b.linear_A.T@b.linear_precision@lr;grad[self.cindices]+=self.precision@z
        m=mu[self.keep];n=self.counts[self.keep]
        if np.any(m<0) or not np.isfinite(m).all():raise ArithmeticError('Invalid count prediction')
        if np.any((m==0)&(n>0)):return np.inf,np.zeros(len(x)),mu,aux
        ratio=np.divide(n,m,out=np.zeros_like(n),where=m>0)
        grad+=jac[self.keep].T@(1-ratio)
        # Stable deviance expression, including the full constant for audits.
        nz=n>0;deviance=m.copy();delta=(m[nz]-n[nz])/n[nz]
        near=abs(delta)<.5;terms=np.empty_like(delta)
        terms[near]=n[nz][near]*(delta[near]-np.log1p(delta[near]))
        terms[~near]=m[nz][~near]-n[nz][~near]+xlogy(n[nz][~near],n[nz][~near]/m[nz][~near])
        deviance[nz]=terms
        constant=np.sum(n-xlogy(n,n)+gammaln(n+1))
        return float(deviance.sum()+constant+aux),grad,mu,aux

    def evaluate(self,x):
        x=np.asarray(x,float)
        if x.shape!=self.initial.shape or not np.isfinite(x).all() or np.any(x<self.lower) or np.any(x>self.upper):raise ValueError('Parameter domain')
        fractions=self.offsets+self.F@x
        if np.any(fractions<0) or np.any(fractions>1):raise ValueError('Fraction domain')
        nll,g,mu,aux=self._compute(x)
        half_life=self.config['Xe124']['half_life_1e22yr']
        if self.source_constraint:
            half_life+=np.hypot(self.config['Xe124']['stat'],self.config['Xe124']['sys'])*x[self.index['half_life_z']]
        return dict(nll=nll,parameters=dict(zip(self.names,map(float,x))),expected=mu.tolist(),auxiliary_nll=aux,
                    gradient=g.tolist(),source_activity_decays=source_decays(self.config,half_life),
                    inference_tier=self.spec.inference_tier,likelihood_hash=self.likelihood_hash,dataset_hash=self.dataset_hash,
                    local_pvalue=None,global_pvalue=None,version=VERSION)

    def profile(self,fixed=None,*,warm=None,max_evaluations=5000,max_iterations=900,tolerance=5e-5):
        fixed=dict(fixed or {})
        if self.source_constraint:fixed['Xe124']=1.
        if not set(fixed)<=set(self.names):raise ValueError('Unknown fixed parameter')
        x0=self.initial.copy() if warm is None else np.array([warm[n] for n in self.names])
        for n,v in fixed.items():x0[self.index[n]]=v
        self.evaluate(x0)
        free=np.array([i for i,n in enumerate(self.names) if n not in fixed]);calls=0;best=None;rejected=0
        barrier_origin=max(1e8,abs(self._compute(x0)[0])*100)
        class Budget(Exception):pass
        def fun(z):
            nonlocal calls,best,rejected
            if calls>=max_evaluations:raise Budget()
            calls+=1;x=x0.copy();x[free]=z
            fractions=self.offsets+self.F@x
            lo=np.minimum(fractions,0.);hi=np.maximum(fractions-1,0.)
            if np.any(lo<0) or np.any(hi>0):
                # SLSQP may trial points outside its linear constraints. This
                # is an optimization-domain barrier, never a physical count
                # or a likelihood; infeasible points cannot be retained.
                rejected+=1
                return barrier_origin*(1+lo@lo+hi@hi),(2*barrier_origin*self.F.T@(lo+hi))[free]
            val,grad,_,_=self._compute(x)
            if np.isfinite(val) and (best is None or val<best[0]):best=(val,x.copy(),grad.copy())
            return val,grad[free]
        F=self.F[:,free];off=self.offsets+self.F@x0-F@x0[free]
        constraints=[dict(type='ineq',fun=lambda z:np.r_[off+F@z,1-off-F@z],jac=lambda z:np.vstack([F,-F]))]
        exhausted=False
        try:
            r=minimize(fun,x0[free],jac=True,method='SLSQP',bounds=list(zip(self.lower[free],self.upper[free])),
                       constraints=constraints,options={'maxiter':max_iterations,'ftol':1e-10})
            success=bool(r.success);message=str(r.message)
        except Budget:exhausted=True;success=False;message='budget exhausted'
        if best is None:raise ArithmeticError('No finite fit point')
        _,x,g=best;normals=[]
        for j,i in enumerate(free):
            v=np.eye(len(free))[j]
            if x[i]-self.lower[i]<=1e-7:normals.append(v)
            if self.upper[i]-x[i]<=1e-7:normals.append(-v)
        for j,f in enumerate(self.offsets+self.F@x):
            if f<=1e-7:normals.append(F[j])
            if 1-f<=1e-7:normals.append(-F[j])
        stationarity=g[free].copy()
        if normals:
            A=np.array(normals).T;mult,_=nnls(A,stationarity,maxiter=10000);stationarity-=A@mult
        kkt=float(abs(stationarity).max())
        return dict(converged=success and not exhausted and kkt<=tolerance,kkt=kkt,message=message,
                    optimizer_evaluations=calls,infeasible_trials_rejected=rejected,fixed=fixed,evaluation=self.evaluate(x))
