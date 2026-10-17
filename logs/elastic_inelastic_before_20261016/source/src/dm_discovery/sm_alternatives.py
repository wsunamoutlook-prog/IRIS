"""Paired SM alternatives; measured transfers remain conditional assumptions.

Elastic neutron spectra are positive mixtures at declared incident energies.
Their coefficients count selected events across the three exclusive samples,
not a source flux. This does not simulate transport or certify a source model.
"""
import numpy as np
from .atmospheric_likelihood import AtmosphericLikelihood
from .lz_ec_measured import normalized
from .schemas import digest

VERSION='sm-elastic-neutron-paired-1.0.0'


class SMAlternativesLikelihood(AtmosphericLikelihood):
    def __init__(self,*args,neutron_tensors,neutron_labels,
                 neutron_science_constraint=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.neutron_tensors=list(neutron_tensors);self.neutron_labels=list(neutron_labels)
        if (not self.neutron_tensors or len(self.neutron_tensors)!=len(self.neutron_labels)
            or len(self.neutron_labels)!=len(set(self.neutron_labels))):
            raise ValueError('Distinct matched neutron spectra required')
        self.neutron_science_constraint=neutron_science_constraint
        if neutron_science_constraint is not None:
            mean,sigma=neutron_science_constraint
            if mean<0 or sigma<=0:raise ValueError('Invalid external neutron rate measurement')
        c=next(c for c in self.spec.components if c.name=='neutron')
        expected={'science':(1.,{'lambda_PN':-1.,'lambda_DN':-1.}),
                  'prompt':(0.,{'lambda_PN':1.}), 'delayed':(0.,{'lambda_DN':1.})}
        for s in self.spec.samples:
            scale=sum(c.expected_counts[s.name]);f=c.fractions[s.name]
            if s.name in expected:
                off,coef=expected[s.name]
                if not np.isclose(scale,1.) or f.offset!=off or f.coefficients!=coef:
                    raise ValueError('Unexpected neutron exclusive partition')
            elif scale!=0:raise ValueError('Neutron control response not implemented')
        old=len(self.names);self.neutron_names=tuple('neutron_'+s+'_total' for s in self.neutron_labels)
        if set(self.neutron_names)&set(self.names):raise ValueError('Duplicate neutron parameter')
        self.names+=self.neutron_names;self.index={n:i for i,n in enumerate(self.names)}
        k=len(self.neutron_names);self.lower=np.r_[self.lower,np.zeros(k)]
        self.upper=np.r_[self.upper,np.full(k,200.)];self.initial=np.r_[self.initial,np.full(k,.1/k)]
        self.F=np.pad(self.F,((0,0),(0,k)))
        self.likelihood_hash=digest(dict(parent=self.likelihood_hash,version=VERSION,
            labels=self.neutron_labels,rate_constraint=neutron_science_constraint,
            tensors=[digest(t.coefficients.tolist()) for t in self.neutron_tensors]))

    def prediction(self,x):
        mu,jac,components=super().prediction(x)
        gains=x[[self.index['gain1_z'],self.index['gain2_z']]]
        values,derivatives=self.bank['ordinary'].evaluate(gains)
        k=self.bank['ordinary_keys'].index('neutron');shape,dshape=normalized(values[k],derivatives[:,k])
        n=self.index['neutron_total'];jp,jd=[self.index[a] for a in ('lambda_PN','lambda_DN')]
        partitions={'science':(1-x[jp]-x[jd],-1.,-1.),'prompt':(x[jp],1.,0.),'delayed':(x[jd],0.,1.)}
        components.pop('neutron')
        for s,(f,dp,dd) in partitions.items():
            sl=self.base.slices[s]
            jac[sl,n]-=f*shape.ravel();jac[sl,jp]-=x[n]*dp*shape.ravel();jac[sl,jd]-=x[n]*dd*shape.ravel()
            for axis,name in enumerate(('gain1_z','gain2_z')):
                jac[sl,self.index[name]]-=x[n]*f*dshape[axis].ravel()
        for name,tensor in zip(self.neutron_names,self.neutron_tensors):
            v,dv=tensor.evaluate(gains);shape,dshape=normalized(v,dv);j=self.index[name];cv=np.zeros_like(mu)
            for s,(f,dp,dd) in partitions.items():
                sl=self.base.slices[s];cv[sl]=x[j]*f*shape.ravel()
                jac[sl,j]+=f*shape.ravel();jac[sl,jp]+=x[j]*dp*shape.ravel();jac[sl,jd]+=x[j]*dd*shape.ravel()
                for axis,g in enumerate(('gain1_z','gain2_z')):
                    jac[sl,self.index[g]]+=x[j]*f*dshape[axis].ravel()
            components[name]=cv
        # Sum positive components rather than subtract nearly equal arrays.
        return sum(components.values()),jac,components

    def _compute(self,x):
        nll,grad,mu,aux=super()._compute(x)
        if self.neutron_science_constraint is not None:
            mean,sigma=self.neutron_science_constraint
            ids=[self.index[n] for n in self.neutron_names]
            jp,jd=[self.index[a] for a in ('lambda_PN','lambda_DN')]
            total=sum(x[ids]);fraction=1-x[jp]-x[jd];res=(total*fraction-mean)/sigma
            term=res**2/2+np.log(sigma*np.sqrt(2*np.pi))
            grad[ids]+=res*fraction/sigma;grad[jp]-=res*total/sigma;grad[jd]-=res*total/sigma
            nll+=term;aux+=term
        return nll,grad,mu,aux

    def profile(self,fixed=None,**kwargs):
        fixed=dict(fixed or {});fixed['neutron_total']=0.
        return super().profile(fixed,**kwargs)
