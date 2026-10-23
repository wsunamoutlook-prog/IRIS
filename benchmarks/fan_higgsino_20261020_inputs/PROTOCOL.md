# Fan--Reece Higgsino comparison, frozen before evaluation

The user requested the Higgsino model and published parameters be evaluated
against our results. This is a separate reference calculation, never input to
the cold-start random search or the ongoing agent campaign.

Source: Fan and Reece, *Higgsino Above the Sea of Fog*, arXiv:2609.01504v3,
https://arxiv.org/html/2609.01504v3, Sec. 3.1, Eqs. 8--9 and Fig. 3.
The current version corrects the historical normalization by a factor of four:
sigma_n is approximately 7.4e-39 cm^2, not the v1 value 2e-39.
Use the existing tested off-diagonal vector-Z factory without rescaling.
Its neutron coefficient is GF/sqrt(2), and Cp/Cn=-(1-4 sin^2 thetaW).
The factory includes the coherent vector-nucleon channel, not a complete SUSY
model, relic-density calculation, solar-capture calculation, or annihilation.

Six fixed cases, chosen before seeing any new score:

1. Thermal reference: mass 1100 GeV, splitting +350 keV, fixed weak couplings.
2. The same mass/splitting/interaction shape with profiled amplitude, explicitly
   a shape diagnostic rather than the fixed-coupling Higgsino prediction.
3. Fixed weak couplings at mass 1100 GeV, splitting +340 keV.
4. Fixed weak couplings at mass 1100 GeV, splitting +360 keV.
5. Saved maximum-q random-search winner from the entropy100 run (theory 012).
6. Saved maximum-q champion among the agent's first 30 completed rounds.

Cases 3--4 sample the published 340--360 keV range; they do not constitute an
optimization or a global maximum certificate. There is no DE or model proposal
call in this run. All card parameters are frozen; normal nuisance profiling
and, only for cases 2/5/6, signal-amplitude profiling remain enabled.

Fixed Higgsino cards use the registered pure-doublet radiative decay population,
age 4.35e17 seconds, initial excited number fraction 1/2, total present local DM
fraction one. At positive splitting the surviving lighter-state fraction is
one to numerical precision. The shape diagnostic explicitly conditions on
incoming fraction one and does not borrow the fixed-particle lifetime label.

Use the active cluster evaluator 0.21.4, its exact validated scientific source,
frozen events, latest measured-EC response, tagged-neutron background, auxiliary
constraints, nuclear bank, partial-wave grid and numerical tolerances. Reuse
the passed 1303-test certificate only if its source hash still matches. Every
candidate still undergoes its own kinematic, population, matching, finite-energy
unitarity and nuisance-convergence checks. Failures remain unscored.

Use the common frozen SHM: rho=0.3 GeV/cm^3, v0=220, vesc=544, vlab=232 km/s.
This differs from the paper's rho=0.4, vesc=540 and annually averaged halo.
The paper uses a background-free one-event fit and a different response
approximation. Thus this measures their reference model in OUR common
approximate recast; it does not reproduce their published likelihood or LZ's
official likelihood. The LMC branch is outside this calculation.

Primary statistic: raw q=2(NLL_background-NLL_model), without heuristic complexity
penalty. For the fixed model q is signed and can be negative. No p-value, sigma,
discovery claim, or model preference corrected for parameter searches is inferred.
Saved champions were selected with different search histories and budgets;
their rescoring is not a fair-budget test of whether an agent is useful.

Budget: six physics evaluations, at most 21 nuisance-profile attempts including
the common null, at most 5000 objective evaluations per profile, 105000 reserved
objective evaluations. Cluster only, one CPU, 8 GB, 30-minute Slurm wall limit.
Preserve all existing campaigns. Store complete cards, source/input hashes,
passed validation, null fit, work journal, candidate diagnostics and scores in
a fresh independent output directory. No fit or scan runs on the local CPU.
