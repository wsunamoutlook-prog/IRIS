"""Deterministic search diagnostics, not parameter uncertainty or evidence."""
import math
from .search_objective import value, winner as choose_winner

from .mass_domain import MASS_MIN_GEV, MASS_MAX_GEV
from .splitting_domain import DELTA_MIN_KEV, DELTA_MAX_KEV, interval_at_mass
from .unified_schema import leaf

VERSION='parameter-feedback-2'
BOUNDARY_FRACTION=.01


def coordinate_report(item,best_x):
    initial,bounds=item.optimizer_coordinates()
    seed=item.card();seed_data=item.parameter_data()
    best_card=item.at(best_x) if best_x is not None else None
    best_data=item.at(best_x,return_data=True) if best_card else None
    rows=[]
    for i,p in enumerate(item.coordinates):
        obj,key=leaf(seed_data,p.path)
        row=dict(path=p.path,scale=p.scale,declared_bounds=[p.lower,p.upper],
                 initial_value=obj[key],initial_coordinate=initial[i],optimizer_bounds=list(bounds[i]),
                 best_value=None,best_coordinate=None,near_boundary=[])
        if best_data is not None:
            obj,key=leaf(best_data,p.path)
            low,high=(interval_at_mass(p,best_card.mass_GeV,best_card.halo) if p.scale=='endo_fraction' else (p.lower,p.upper))
            fraction=(best_x[i]-bounds[i][0])/(bounds[i][1]-bounds[i][0])
            row.update(best_value=obj[key],best_coordinate=best_x[i],effective_bounds_at_best=[low,high],
                       relative_position_in_optimizer_interval=fraction)
            for side,distance,edge in [('lower',fraction,low),('upper',1-fraction,high)]:
                if distance>BOUNDARY_FRACTION:continue
                kind='proposal_box'
                if p.path=='mass_GeV' and edge in (MASS_MIN_GEV,MASS_MAX_GEV):kind='run_domain'
                if p.path=='delta_keV':
                    if edge==0:kind='branch_zero'
                    elif p.scale=='endo_fraction' and side=='upper' and high<p.upper:kind='halo_threshold'
                    elif edge in (DELTA_MIN_KEV,DELTA_MAX_KEV):kind='run_domain'
                row['near_boundary'].append(dict(side=side,kind=kind))
        rows.append(row)
    return rows


def summarize(item,rows,best,config,solver):
    """Scored points only; optimizer sentinels never become scores or progress."""
    progress=[];winner=None;best_q=None;best_reward=None
    for index,row in enumerate(rows):
        generation=index//config.de_population if item.coordinates else 0
        if not progress or progress[-1]['generation']!=generation:
            progress.append(dict(generation=generation,evaluations=0,scored=0,best_reward_so_far=None,best_q_so_far=None))
        progress[-1]['evaluations']+=1
        if value(row,config.search_metric) is not None:
            progress[-1]['scored']+=1
            winner=choose_winner([winner,row],config.search_metric)
        best_q=choose_winner([best_q,row],'q')
        best_reward=choose_winner([best_reward,row],'reward')
        if winner is not None:
            progress[-1].update(best_score_so_far=winner[config.search_metric])
        progress[-1].update(best_q_so_far=None if best_q is None else best_q['q'],
                            best_reward_so_far=None if best_reward is None else best_reward['reward'])
    coordinates=coordinate_report(item,best['x'] if best else None)
    boundary=[dict(path=r['path'],**side) for r in coordinates for side in r['near_boundary']]
    return dict(version=VERSION,search_metric=config.search_metric,coordinates=coordinates,boundary_flags=boundary,
        boundary_fraction=BOUNDARY_FRACTION,boundary_metric='fraction of transformed optimizer interval, not confidence interval',
        free_parameter_count=len(item.coordinates),population_size=config.de_population if item.coordinates else 0,
        generation_budget=config.de_generations if item.coordinates else 0,evaluations=len(rows),
        optimizer_status='not_run_fixed_point' if not item.coordinates else 'no_scored_point' if best is None else 'population_tolerance' if solver['success'] else 'budget_or_solver_stop',
        solver=solver,progress=progress,global_optimum_certified=False,
        parameter_uncertainties_estimated=False,
        interpretation='Agent may change approved parameter subsets, boxes and seeds in a later budgeted proposal. Boundary flags and a flat trace do not prove an optimum. Do not widen a physical/run boundary or reinterpret unsupported points as exclusions.')
