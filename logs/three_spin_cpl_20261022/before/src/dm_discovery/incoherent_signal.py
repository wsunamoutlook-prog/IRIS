"""Exact nuisance-dependent mixture for mutually exclusive final states.

Wrap only the signal entry in an ordinary response bank. Background entries
are copied unchanged. The caller must include the member hashes and weights
in the likelihood identity; this object is deliberately not a new log-polynomial
interpolant and has no misleading `coefficients` serialization.
"""
import numpy as np
from .lz_ec_measured import normalized


class IncoherentSignalBank:
    def __init__(self,base,index,tensors,counts):
        self.base=base;self.index=index;self.tensors=tuple(tensors)
        self.counts=np.asarray(counts,float)
        if len(self.tensors)!=len(self.counts) or not len(self.counts) or not np.isfinite(self.counts).all() or np.any(self.counts<0) or self.counts.sum()<=0:
            raise ValueError('Finite nonnegative rates and nonempty signal mixture required')
        self.total=float(self.counts.sum());self.weights=self.counts/self.total
    def evaluate(self,z):
        v,dv=self.base.evaluate(z);v=v.copy();dv=dv.copy();signal=0.;derivative=0.
        for w,t in zip(self.weights,self.tensors):
            p,dp=normalized(*t.evaluate(z));signal=signal+w*p;derivative=derivative+w*dp
        v[self.index]=signal;dv[:,self.index]=derivative
        return v,dv
