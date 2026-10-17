"""Bounded restart when a converged SLSQP value still fails the KKT gate.

This changes only the restart point. The likelihood, bounds, auxiliary data
and final core-engine KKT acceptance criterion remain unchanged.
"""
import json
import numpy as np
from scalar_space_search_20261016 import append

class ProfilePolishMixin:
    def profile(self,e,key,fixed=None,warm=None):
        try:return super().profile(e,key,fixed,warm)
        except ArithmeticError as exc:
            if str(exc)!='Unresolved nuisance profile':raise
        saved=json.loads((self.out/'failed_profiles'/f'{self.profiles:04}.json').read_text())
        x=np.array([saved['evaluation']['parameters'][n] for n in e.names])
        fixed_names=set(saved['fixed']);records=[];calls=0
        for sweep in range(3):
            val,g,_,_=e._compute(x);calls+=1
            eligible=[i for i,n in enumerate(e.names) if n not in fixed_names and
                      x[i]-e.lower[i]>1e-7 and e.upper[i]-x[i]>1e-7 and abs(g[i])>5e-5]
            if not eligible:break
            changed=False
            for i in sorted(eligible,key=lambda i:-abs(g[i])):
                step=min(np.sqrt(np.finfo(float).eps)*max(1.,abs(x[i])),
                         .25*(x[i]-e.lower[i]),.25*(e.upper[i]-x[i]))
                plus=x.copy();minus=x.copy();plus[i]+=step;minus[i]-=step
                try:
                    gp=e._compute(plus)[1][i];gm=e._compute(minus)[1][i];calls+=2
                except (ValueError,ArithmeticError):continue
                curvature=(gp-gm)/(2*step)
                if not np.isfinite(curvature) or curvature<=0:continue
                proposal=x.copy();proposal[i]-=g[i]/curvature
                if not e.lower[i]<=proposal[i]<=e.upper[i]:continue
                try:
                    e.evaluate(proposal) # also checks coupled fraction bounds
                    newval,newg,_,_=e._compute(proposal);calls+=2
                except (ValueError,ArithmeticError):continue
                roundoff=32*np.finfo(float).eps*max(1.,abs(val))
                if newval<=val+roundoff and abs(newg[i])<.5*abs(g[i]):
                    records.append(dict(parameter=e.names[i],before=float(x[i]),after=float(proposal[i]),
                        gradient_before=float(g[i]),gradient_after=float(newg[i]),curvature=float(curvature),
                        nll_before=float(val),nll_after=float(newval),roundoff_allowance=float(roundoff)))
                    x=proposal;val=newval;g=newg;changed=True
            if not changed:break
        append(self.out/'profile_polish.jsonl',dict(key=key,failed_profile_id=self.profiles,
            finite_difference_and_evaluation_calls=calls,corrections=records,
            final_KKT_tolerance_unchanged=5e-5,likelihood_changed=False))
        if not records:raise ArithmeticError('Nuisance polish found no admissible improving restart')
        # A restart still has to pass the ordinary convergence, KKT and
        # independent NLL checks. No failed fit is relabelled as passed.
        return super().profile(e,key+'/diagonal_polish',fixed,dict(zip(e.names,map(float,x))))
