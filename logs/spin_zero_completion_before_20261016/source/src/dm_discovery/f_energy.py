"""Bounded positive energy quadrature with response-weighted convergence.

Refinement affects the integration only, not the frozen detector or nuclear
model. A failed tolerance is numerical_unresolved and cannot receive reward.
"""
import numpy as np
from .f_nuclear import recoil_rate


def aggregate(grid,energy,weights,rate):
    ix=np.minimum(np.searchsorted(grid,energy,side='right')-1,len(grid)-2)
    a=(energy-grid[ix])/(grid[ix+1]-grid[ix]);out=np.zeros(len(grid))
    np.add.at(out,ix,weights*rate*(1-a));np.add.at(out,ix+1,weights*rate*a)
    return out


def integrated_weights(card,bank,grid,acceptance,tolerance=1e-5):
    """L1 change of accepted response weights bounds bin-integral changes.

    The column acceptance is the same at all declared gain nodes. Testing it
    avoids normalization by unobserved recoil weight outside the acceptance.
    """
    old=None;history=[]
    for step in (.5,.25,.125,.0625,.03125):
        energy=np.arange(1.,700.+step/2,step);weights=np.full(len(energy),step);weights[[0,-1]]*=.5
        rate,audit=recoil_rate(card,energy,bank,return_audit=True)
        current=aggregate(grid,energy,weights,rate);norm=float(current@acceptance)
        if norm<=0:raise NotImplementedError('No accepted signal; closed support/leading cancellations are unscored')
        err=float(abs(current-old)@acceptance/norm) if old is not None else None
        history.append(dict(step_keV=step,response_weight_l1_change=err))
        if err is not None and err<tolerance:
            audit['energy_quadrature']=dict(method='bounded trapezoid refinement',tolerance=tolerance,history=history,
                                           accepted_step_keV=step,uniform_physics_error_bound=False)
            return current,audit,dict(energy_keV=energy.tolist(),rate_per_kg_day_keV=rate.tolist(),integration_weights_keV=weights.tolist())
        old=current
    raise ArithmeticError('Energy quadrature failed the declared response-weighted refinement tolerance')
