"""Exact canonicalization and guarded evaluation of the finite polynomial AST.

Constants denote their stored IEEE-754 values. Exact arithmetic cannot recover
digits lost before construction of the card. It can prevent subsequent loss.
This does not stabilize arbitrary functions or spin-matrix cancellations.
"""
from fractions import Fraction
from functools import lru_cache
import math
import numpy as np
from .amplitude_numerics import NumericalAmplitudeError


@lru_cache(maxsize=4096)
def exact_polynomial(expr):
    def mul(a,b):
        out={}
        for (i,j),v in a.items():
            for (k,l),w in b.items():out[i+k,j+l]=out.get((i+k,j+l),Fraction(0))+v*w
        return {k:v for k,v in out.items() if v}
    if expr.op=='constant':out={(0,0):Fraction(expr.value)} if expr.value else {}
    elif expr.op=='x':out={(1,0):Fraction(1)}
    elif expr.op=='y':out={(0,1):Fraction(1)}
    elif expr.op=='add':
        out={}
        for arg in expr.args:
            for k,v in exact_polynomial(arg):out[k]=out.get(k,Fraction(0))+v
    else:
        out={(0,0):Fraction(1)}
        for arg in (expr.args if expr.op=='multiply' else expr.args*expr.power):
            out=mul(out,dict(exact_polynomial(arg)))
    return tuple(sorted((k,v) for k,v in out.items() if v))


def rounded(value):
    try:result=float(value)
    except OverflowError as e:raise NumericalAmplitudeError('Polynomial exceeds floating-point range') from e
    if not math.isfinite(result) or (result==0 and value):
        raise NumericalAmplitudeError('Nonzero polynomial cannot be represented at requested precision')
    if result and abs(result)<np.finfo(float).tiny and abs(Fraction(result)-value)>abs(value)*Fraction(1,10**12):
        raise NumericalAmplitudeError('Subnormal polynomial exceeds relative precision tolerance')
    return result


def evaluate(expr,x,y=0.):
    x,y=np.broadcast_arrays(np.asarray(x,dtype=float),np.asarray(y,dtype=float))
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise NumericalAmplitudeError('Nonfinite polynomial argument')
    poly=exact_polynomial(expr)
    if not poly:return np.zeros_like(x) if x.ndim else 0.
    out=np.zeros_like(x);magnitude=np.zeros_like(x)
    try:coeff=[rounded(v) for _,v in poly]
    except NumericalAmplitudeError:coeff=None
    if coeff is not None:
        with np.errstate(over='ignore',under='ignore',invalid='ignore'):
            for ((i,j),_),v in zip(poly,coeff):
                term=v*x**i*y**j;out+=term;magnitude+=abs(term)
        error=(4*expr.degree+4*len(poly)+4)*np.finfo(float).eps*magnitude
        bad=(~np.isfinite(out))|(~np.isfinite(magnitude))|(error>1e-12*abs(out))|(abs(out)<np.finfo(float).tiny)
    else:bad=np.ones(x.shape,dtype=bool)
    # Only ill-conditioned points pay for rational arithmetic. A polynomial
    # identity is simplified before this stage; no epsilon zero clipping.
    for index in np.argwhere(bad):
        key=tuple(index);xx=Fraction(float(x[key]));yy=Fraction(float(y[key]))
        value=sum((v*xx**i*yy**j for (i,j),v in poly),Fraction(0))
        out[key]=rounded(value)
    return float(out) if out.ndim==0 else out
