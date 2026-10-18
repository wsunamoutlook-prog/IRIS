"""Coordinate preconditioning of the unchanged frozen nuisance likelihood.

Uses the native objective, analytic gradient, bounds, linear fraction constraints
and physical-coordinate KKT test. Fisher diagonal sets optimizer units only; it
is not added to the likelihood and is not used as a posterior approximation.
"""
import numpy as np
from scipy.optimize import minimize,nnls


def scaled_profile(engine,fixed=None,*,warm=None,max_evaluations=5000,max_iterations=900,tolerance=5e-5):
    fixed=dict(fixed or {});fixed['neutron_total']=0.
    if engine.source_constraint:fixed['Xe124']=1.
    if engine.free_bands:fixed['atmospheric_NR']=1.
    if not set(fixed)<=set(engine.names):raise ValueError('Unknown fixed parameter')
    x0=engine.initial.copy() if warm is None else np.array([warm[n] for n in engine.names])
    for name,value in fixed.items():x0[engine.index[name]]=value
    engine.evaluate(x0)
    free=np.array([i for i,n in enumerate(engine.names) if n not in fixed])
    mu,jac,_=engine.prediction(x0);w=np.divide(1,mu,out=np.zeros_like(mu),where=mu>0)
    h=(jac*jac).T@w;b=engine.base
    h[b.aux_indices]+=np.diag(b.aux_precision)
    h[:engine.n0]+=np.diag(b.linear_A.T@b.linear_precision@b.linear_A)
    h[engine.cindices]+=np.diag(engine.precision)
    scale=np.clip(1/np.sqrt(np.maximum(h[free],1e-12)),1e-5,1e5)
    calls=0;best=None;rejected=0
    barrier_origin=max(1e8,abs(engine._compute(x0)[0])*100)
    class Budget(Exception):pass
    def fun(z):
        nonlocal calls,best,rejected
        if calls>=max_evaluations:raise Budget()
        calls+=1;x=x0.copy();x[free]=z*scale
        fractions=engine.offsets+engine.F@x;lo=np.minimum(fractions,0.);hi=np.maximum(fractions-1,0.)
        if np.any(lo<0) or np.any(hi>0):
            rejected+=1
            return barrier_origin*(1+lo@lo+hi@hi),(2*barrier_origin*engine.F.T@(lo+hi))[free]*scale
        val,grad,_,_=engine._compute(x)
        if np.isfinite(val) and (best is None or val<best[0]):best=(val,x.copy(),grad.copy())
        return val,grad[free]*scale
    F=engine.F[:,free];off=engine.offsets+engine.F@x0-F@x0[free];FS=F*scale
    constraints=[dict(type='ineq',fun=lambda z:np.r_[off+FS@z,1-off-FS@z],jac=lambda z:np.vstack([FS,-FS]))]
    exhausted=False
    try:
        r=minimize(fun,x0[free]/scale,jac=True,method='SLSQP',bounds=list(zip(engine.lower[free]/scale,engine.upper[free]/scale)),
            constraints=constraints,options={'maxiter':max_iterations,'ftol':1e-12})
        success=bool(r.success);message=str(r.message)
    except Budget:exhausted=True;success=False;message='budget exhausted'
    if best is None:raise ArithmeticError('No finite fit point')
    _,x,g=best;normals=[]
    for j,i in enumerate(free):
        v=np.eye(len(free))[j]
        if x[i]-engine.lower[i]<=1e-7:normals.append(v)
        if engine.upper[i]-x[i]<=1e-7:normals.append(-v)
    for j,f in enumerate(engine.offsets+engine.F@x):
        if f<=1e-7:normals.append(F[j])
        if 1-f<=1e-7:normals.append(-F[j])
    stationarity=g[free].copy()
    if normals:
        A=np.array(normals).T;mult,_=nnls(A,stationarity,maxiter=10000);stationarity-=A@mult
    kkt=float(abs(stationarity).max())
    return dict(converged=success and not exhausted and kkt<=tolerance,kkt=kkt,message=message,
        optimizer_evaluations=calls,infeasible_trials_rejected=rejected,fixed=fixed,evaluation=engine.evaluate(x),
        optimizer='SLSQP in Fisher-diagonal coordinates; native physical-coordinate KKT',coordinate_scales=scale.tolist())
