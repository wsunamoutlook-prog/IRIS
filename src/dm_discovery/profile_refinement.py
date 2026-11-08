"""Numerical refinement of the frozen measured likelihood, without changing its inputs.

The solver is extracted from MeasuredLikelihood.profile. The original response/
likelihood module remains byte-identical to the frozen bank's source checksum.
The subclass normalization locks below mirror its public profile entry points.
"""
import numpy as np
from scipy.optimize import minimize, nnls
from .lz_ec_measured import MeasuredLikelihood
from .atmospheric_likelihood import AtmosphericLikelihood
from .sm_alternatives import SMAlternativesLikelihood


def refined_profile(self,fixed=None,*,warm=None,max_evaluations=5000,max_iterations=900,tolerance=5e-5,
            objective_tolerance=1e-10):
    if not np.isfinite(objective_tolerance) or not 0<objective_tolerance<=1e-10:
        raise ValueError('Objective tolerance must be positive and no looser than 1e-10')
    if type(self) not in (MeasuredLikelihood,AtmosphericLikelihood,SMAlternativesLikelihood):
        raise TypeError('Unsupported likelihood subclass normalization policy')
    fixed=dict(fixed or {})
    if isinstance(self,SMAlternativesLikelihood):fixed['neutron_total']=0.
    if isinstance(self,AtmosphericLikelihood) and self.free_bands:fixed['atmospheric_NR']=1.
    if self.source_constraint:fixed['Xe124']=1.
    if not set(fixed)<=set(self.names):raise ValueError('Unknown fixed parameter')
    x0=self.initial.copy() if warm is None else np.array([warm[n] for n in self.names])
    for n,v in fixed.items():x0[self.index[n]]=v
    self.evaluate(x0)
    free=np.array([i for i,n in enumerate(self.names) if n not in fixed]);calls=0;best=None;last=None;rejected=0
    barrier_origin=max(1e8,abs(self._compute(x0)[0])*100)
    class Budget(Exception):pass
    def fun(z):
        nonlocal calls,best,last,rejected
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
        if np.isfinite(val):
            last=(val,x.copy(),grad.copy())
            if best is None or val<best[0]:best=last
        return val,grad[free]
    F=self.F[:,free];off=self.offsets+self.F@x0-F@x0[free]
    constraints=[dict(type='ineq',fun=lambda z:np.r_[off+F@z,1-off-F@z],jac=lambda z:np.vstack([F,-F]))]
    exhausted=False
    try:
        r=minimize(fun,x0[free],jac=True,method='SLSQP',bounds=list(zip(self.lower[free],self.upper[free])),
                   constraints=constraints,options={'maxiter':max_iterations,'ftol':objective_tolerance})
        success=bool(r.success);message=str(r.message)
    except Budget:exhausted=True;success=False;message='budget exhausted'
    if best is None:raise ArithmeticError('No finite fit point')
    def residual(point):
        _,x,g=point;normals=[]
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
        return float(abs(stationarity).max())
    kkt=residual(best);terminal_selection=None
    if success and not exhausted and kkt>tolerance:
        # Strict best-NLL retention can discard a converged terminal point when
        # the two float NLLs are exactly tied. Do not relax either NLL or KKT:
        # retain the terminal point only if its NLL is no higher and its original
        # projected residual is smaller. Preserve the existing finite budget.
        terminal=last if last is not None and np.array_equal(last[1][free],r.x) else None
        if terminal is None and calls<max_evaluations:
            prior=best
            fun(r.x)
            if last is not None and np.array_equal(last[1][free],r.x):terminal=last
            # Keep the original selection until both criteria are checked.
            best=prior
        if terminal is not None and terminal[0]<=best[0]:
            candidate_kkt=residual(terminal)
            if candidate_kkt<kkt:
                terminal_selection=dict(prior_kkt=kkt,terminal_kkt=candidate_kkt,
                    prior_nll=best[0],terminal_nll=terminal[0],nll_increased=False)
                best=terminal;kkt=candidate_kkt
    _,x,g=best
    return dict(converged=success and not exhausted and kkt<=tolerance,kkt=kkt,message=message,
                optimizer_evaluations=calls,infeasible_trials_rejected=rejected,fixed=fixed,evaluation=self.evaluate(x),
                objective_tolerance=objective_tolerance,kkt_tolerance=tolerance,
                terminal_selection=terminal_selection)
