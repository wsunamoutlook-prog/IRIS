"""Bounded DE coordinates and frozen-response bridge for ScalarSpace.

Full contact grammar and scorable t-only search have different coverage.
Every proposal is an amplitude, with a sum over all requested spin directions.
"""
import numpy as np
from scipy.special import logsumexp
from .scalar_space import ScalarSpace,ScalarTerm,rate
from .f_grammar import Expression
from .spin_comparison import SharedForward,energy_knots
from .f_energy import aggregate
from .lz_ec_measured import LogTensor

BRANCHES=('elastic','endothermic','exothermic')
SCALES={'S':1.,'P':10.,'V':1.,'A':1000.}

def bounds(support,branch):
    if branch not in BRANCHES or not support or any(x not in SCALES for x in support):raise ValueError('Unknown support/branch')
    return [(np.log10(500.),np.log10(5000.))]+([] if branch=='elastic' else ([(0.,400.)] if branch=='endothermic' else [(-400.,0.)]))+[(-1.,1.)]*(len(support)*(4 if branch=='elastic' else 8))

def make(support,branch,x):
    b=bounds(support,branch)
    if len(x)!=len(b) or not np.isfinite(x).all() or any(not lo<=v<=hi for v,(lo,hi) in zip(x,b)):raise ValueError('Outside declared search bounds')
    offset=1 if branch=='elastic' else 2;coeff=np.array(x[offset:],float);norm=np.linalg.norm(coeff)
    if norm==0:raise ValueError('Zero amplitude has undefined shape; included separately as null')
    coeff/=norm;terms=[];stride=4 if branch=='elastic' else 8
    def expr(a,b):return Expression(op='add',args=(Expression(op='constant',value=float(a)),Expression(op='multiply',args=(Expression(op='constant',value=float(b)),Expression(op='x')))))
    for i,label in enumerate(support):
        a=coeff[stride*i:stride*(i+1)]*SCALES[label];kw=dict(proton=expr(*a[:2]),neutron=expr(*a[2:4]))
        if branch!='elastic':kw.update(proton_imag=expr(*a[4:6]),neutron_imag=expr(*a[6:8]))
        terms.append(ScalarTerm(direction=label,**kw))
    return ScalarSpace(name='scalar_'+branch+'_'+'_'.join(support),species='complex_elastic' if branch=='elastic' else 'complex_transition',
        mass_GeV=float(10**x[0]),delta_keV=0. if branch=='elastic' else float(x[1]),terms=tuple(terms),coefficient_GeV_minus2=1e-6)

def parameter_count(support,branch):
    # Quotient out a common normalization, and transition's common phase.
    # This is grammar parameter count, NOT experimentally identifiable rank.
    return len(bounds(support,branch))-1-(branch!='elastic')

def penalty(support,branch):return .05*parameter_count(support,branch)


def weights(card,bank,grid,acceptance,tolerance=1e-5,rate_function=rate):
    knots=energy_knots(card,grid);lo,hi=knots[:-1],knots[1:];history=[];old=None
    for order in (4,8,16):
        z,w=np.polynomial.legendre.leggauss(order);en=((hi+lo)[:,None]/2+(hi-lo)[:,None]/2*z).ravel();wt=((hi-lo)[:,None]/2*np.broadcast_to(w,(len(lo),order))).ravel()
        r,audit=rate_function(card,en,bank,True);out=aggregate(grid,en,wt,r);norm=float(out@acceptance)
        if norm<=0:raise NotImplementedError('No accepted leading signal; not a physical exclusion')
        err=None if old is None else float(abs(out-old)@acceptance/norm);history.append(dict(order=order,relative_l1=err))
        if err is not None and err<tolerance:
            audit['quadrature']=dict(history=history,tolerance=tolerance);return out,audit
        old=out
    raise ArithmeticError('Scalar response quadrature unresolved')

class ScalarForward(SharedForward):
    rate_function=staticmethod(rate)
    def _weights(self,card):
        return weights(card,self.bank,self.grid,self.acceptance,rate_function=self.rate_function)
    def __call__(self,card,*,direct=False):
        w,audit=self._weights(card)
        if direct:
            use=w>0;values=logsumexp(self.logs[:,use]+np.log(w[use])[None,:,None,None],axis=1)
        else:
            sums=(w@self.scaled).reshape(49,17,56)
            with np.errstate(divide='ignore'):values=np.log(sums)+self.offset
            for i in range(49):
                bad=(sums[i]<1e-250)|~np.isfinite(values[i]);use=w>0
                if bad.any():values[i][bad]=logsumexp(self.logs[i,use][:,bad]+np.log(w[use])[:,None],axis=0)
        total=logsumexp(values,axis=(1,2));count=float(np.exp(total[24])*220*4710)
        if np.max(abs(np.exp(total-total[24])-1))>1e-10:raise ArithmeticError('Gain-dependent selected count')
        audit.update(reference_selected_count=count,signal_kernel_hash=self.hash)
        return LogTensor((values-total[:,None,None]).reshape(7,7,17,56),2),audit,w
