"""Counterfactual only: the heavy fraction a fixed exothermic shape would need.

This does not override the source-free lifetime gate or supply a regeneration
model. No new DE scan or free scattering coupling is introduced.
"""
from pathlib import Path
import argparse
import json
import math
from population_lz_20261018 import Study, write, sha
from dm_discovery.incoming_population import IncomingPopulation, population_audit
from dm_discovery.known_models import higgsino_transition


def run(output, parent):
    study = Study(output, parent)
    card = higgsino_transition(mass_GeV=1080., delta_keV=-350.)
    tensor, audit, _ = study.fw[.5](card)
    full_count = audit['reference_selected_count']
    study.replace(tensor, full_count)
    # Here signal_strength is reinterpreted as a conditional population, with
    # all scattering couplings fixed. The upper bound enforces fraction <= 1.
    study.engine.upper[study.engine.index['signal_strength']] = full_count
    warm = dict(study.null['evaluation']['parameters'], signal_strength=1.)
    fit = study.profile('counterfactual_heavy_fraction', warm=warm)
    count = fit['evaluation']['parameters']['signal_strength']
    fraction = count / full_count
    evolved = card.model_copy(update={'population': IncomingPopulation(
        mode='source_free_two_state', incoming_mass_fraction=None,
        age_seconds=4.35e17, decay_model='pure_higgsino_W_loop')})
    population = population_audit(evolved)
    result = dict(**study.contract,
        runner_sha256_control=sha(Path(__file__)), status='completed',
        kind='counterfactual free population with fixed scattering coupling',
        viable_particle_claim=False, regeneration_computed=False,
        mass_GeV=card.mass_GeV, delta_keV=card.delta_keV,
        full_fraction_count=full_count, selected_count=count,
        fitted_heavy_mass_fraction=fraction,
        conditional_q=2*(study.null['evaluation']['nll']-fit['evaluation']['nll']),
        source_free_population=population,
        log_required_over_primordial_fraction=(math.log(fraction)-population['log_incoming_mass_fraction']) if fraction else None,
        # Number and mass fractions differ at O(delta/m), already treated in
        # population_audit; this is deliberately a dimensioned scale only.
        approximate_replenishment_fraction_per_second=fraction/population['lifetime_seconds'],
        replenishment_note='f/tau scale only; not a source-rate calculation or a regenerated velocity distribution',
        fit=fit, cumulative_DE_reservations=study.calls,
        cumulative_final_profile_reservations=study.final_profiles,
        cumulative_DE_profile_reservations=study.objective_profiles)
    write(output/'summary.json', result)
    print(json.dumps({k:result[k] for k in ('status','selected_count','fitted_heavy_mass_fraction','conditional_q','cumulative_final_profile_reservations')}, indent=2))


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--continue-from',type=Path,required=True)
    args=p.parse_args()
    run(args.output,args.continue_from)
