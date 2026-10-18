# F reliability, incoming-state populations and conditional model checks

Continue the existing amplitude-first project, starting from evaluator 0.18.0.
The prior working tree is intentional and must be snapshotted, not reset.
Do not edit historical results, experimental observations, nuclear response
banks, detector response or background templates. No paid API calls or broad
unbounded searches. Do not infer annihilation/production amplitudes from a
nucleon-only scattering amplitude.

## Frozen experimental contract

Keep activity_selection, dataset hash
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
background hash bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d,
and the existing nuclear/detector inputs. Actual data fits remain
approximate_recast, official_reproduction=false, global_pvalue=null.
Independent algebra/numerical/lifetime controls are synthetic_test and identify
their source hashes, references and assumptions separately.

## Ordered work and bounded scope

1. Audit the scored F grammar and numerical reliability. Improve an actual
   failure mechanism (including cancellation inside coefficient expressions),
   preserve dimension/symmetry/pole constraints, and distinguish exact algebraic
   zeros, unresolved calculations and physical rejection. Test candidate-scale
   invariance, coordinate-degenerate limits and reward behavior. Do not claim
   stable evaluation of arbitrary functions or all 4/16/36 directions.
2. Add explicit incoming-state population metadata and a deterministic adapter
   to the scored spin-0/half/1 signal routes. Keep the density factor separate
   from the scattering amplitude. Conditional fractions are assumptions, not a
   relic-density calculation. Implement a finite source-free two-state decay
   evolution with inverse-branch bookkeeping and stable log survival; track
   when cosmological depletion makes a nonzero signal unavailable.
3. Implement and independently cross-check the stated pure-Higgsino radiative
   decay benchmark from primary literature. Compare endothermic and exothermic
   predictions under the same spectrum and explicit halo population assumptions.
   A mathematically valid inverse amplitude does not establish an excited halo
   population. Regeneration, transport and unspecified source rates remain
   unsupported rather than receiving an arbitrary fitted normalization.
4. Evaluate necessary loops and complementary constraints only where a shared
   physical model supplies the required amplitudes. Radiative decay is itself
   a required one-loop observable. Assess the size/scope of elastic weak-loop
   effects and available complementary inputs; do not manufacture a universal
   Fermi/CMS/IceCube likelihood from nucleon F alone. Declare any model inputs
   or response data blocking an actual constraint score.
5. Recheck retained candidates with frozen data, and perform small paired fits
   where population/physical normalization changes the prediction. Use DE for
   continuous particle parameters with explicit finite bounds and a recorded
   budget; maximum 240 DE objective calls and 24 final nuisance-profile attempts
   in this round. Prior candidates retain their historical records. Log all
   failures and do not reuse stale cached likelihood scores.

## Acceptance and predeclared checks

- Independent finite polynomial/high-precision evaluation: relative 1e-12 for
  resolved outputs; exact zeros must follow an algebraic identity. Unresolved
  nonzero results cannot receive a numerical zero/reward.
- Decay: exact zero-time/stable limits, total number-population conservation in
  the stated one-to-one model, monotone excited fraction and log-survival at
  enormous ages. State explicitly the neglected O(delta/m) density conversion
  if a number fraction is used; preferably implement the mass-weighted mapping.
- Higgsino radiative width: independent expression/quadrature evaluation at
  representative masses, relative 1e-10 for the loop function. Published rounded
  lifetime normalization is an order-one reference (20% tolerance), not a fit
  target; discrepancies require checking vertex/normalization conventions.
- Population factor enters count exactly once; fraction=1 preserves old rates,
  density-rescaling checks relative 1e-10. Fractions and fixed gauge couplings
  cannot be absorbed into an unconstrained fit strength when testing a named
  particle model.
- Old-candidate comparison: current-source full-spin/matching checks plus the
  same likelihood; record any shape/count changes. Separate fixed-card profile
  comparison from new DE exploration and model viability conclusions.
- Existing validator before scans; focused regressions, independent benchmarks,
  full suite after physics changes. Bump evaluator and invalidate score caches.

## Deliverables

Source snapshot and goal MD first; implementation and tests; independent
numerical/lifetime evidence; bounded before/after candidate/parameter table;
final report separating implementation, integration, validation, assumptions,
and unsupported regeneration/UV/experimental inputs. Preserve the open LaTeX
note and all prior data/background assumptions.
