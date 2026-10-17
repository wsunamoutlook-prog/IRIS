# Elastic / inelastic spin-0 and spin-1/2 completion

## Authorized objective

Continue the existing amplitude-first project. Complete executable and verifiable
parts of dark-matter nuclear scattering for both spins; do not change the LZ
observations, background likelihood, response, halo, or historical rankings.
No Lagrangian, electron scattering, absorption, nuclear excitation, spin one,
paid API, or unbounded search is introduced in this round.

## Finite meaning of completeness

External channels are massive chi_i N -> chi_j N, N=p,n, with the same DM spin
on the two dark legs. Elastic, endothermic and exothermic channels are included.
The first coverage target is a finite, possibly redundant nucleon-level local
contact generating set through operator dimension eight. Generic 4/16 spin
coordinates and local generating sets are different objects. A numerical rank
test alone is not a theorem of local completeness. No default P/C/CP or K<=3.
Existing pole / loop constructions remain supported within their prior limits;
this round does not claim all exchanges or all loops.

Three separate scopes must be reported: generated full spin amplitudes; matched
and nuclear-scorable amplitudes; amplitudes actually optimized. General s
dependence, intrinsic nuclear velocities, absent isotope densities, multi-body
currents, species constraints and dark-state populations must never be silently
approximated away. The finite search domain remains mass 500--5000 GeV and
delta -400--400 keV. These are computational choices, not physical mass bounds.
The prediction remains a declared leading one-body nuclear approximation.

## Work order and acceptance

1. Archive current sources/validation and hash frozen inputs. Audit the existing
   scalar D8 certificate and enumerate the fermion Lorentz contact construction,
   explicitly proving its spanning scope or reporting its unresolved assumptions.
   Produce a per-direction generation/matching/nuclear capability inventory.
2. Implement a shared consistent nuclear response for all currently available
   currents, including O3/O12/O15 and their interference. Reuse GCN/JJ55 raw
   inputs. Never combine Helm M with an unrelated Phi interference. Missing open
   Xe124/126 must block the corresponding prediction; where exact kinematics
   closes them, record that fact. Keep the old full-natural-Xe backend available.
3. Extend both-spin proposal/forward interfaces to the newly verified subspace.
   Improve independent p/n and transition-phase support where it can be verified.
   Preserve all failed attempts and distinguish unsupported from physical failure.
4. Validate before any scans. Benchmark full nuclear contractions independently
   against the existing external dmscatter executable: declared tolerance 2e-4
   relative, with a documented absolute tolerance only for genuinely vanishing
   rates. Test pure directions, signed interference and mixed coefficients.
   Full-spin leading-NR diagnostic retains the existing 10% free-nucleon gate;
   this is not a nuclear many-body error estimate. Detector quadrature retains
   relative accepted-weight L1 tolerance 1e-5.
5. Run bounded DE comparisons using fixed data/background and paired nuclear
   assumptions. Start by retaining old feasible candidates in every containing
   search space; do not report a worse local optimum as exclusion of a superset.
   Predeclare each run's bounds, population, seeds and evaluations before running.
   Initial combined budget <=1500 DE evaluations; at most two repeat seeds plus
   bounded leader refinements. Continuous physical parameters use DE; signal
   normalization and common background nuisance use the existing profile solver.
6. Recheck finalists with the full physics gates, independent signal contraction,
   current source hash, and the same alternative nuclear bank where available.
   Report raw likelihood improvement separately from heuristic complexity reward.
   Different nuclear assumptions must not share an unlabeled ranking.

## Statistical and provenance contract

All real-data fits remain approximate_recast; local_pvalue and global_pvalue
remain null. No inherited toy calibration. No new real provider calls. Failed
optimizations are not physical exclusions. Final report includes exact commands,
test and benchmark outcomes, old/new candidates and parameters, source/evaluator
and dataset hashes, and specific blockers with the input or derivation required.
Changing nuclear evaluation invalidates caches and increments evaluator version.
Any unfinished parts stay explicitly unfinished, not redefined as complete.

## On-shell reduction follow-up during the bounded runs

The v1 searches retain their loaded 0.15.0 source snapshots. Version 0.15.1 adds
exact Dirac-equation Ward reductions for own-line V/A contractions, including
terms which vanish elastically but survive for unequal masses. It also makes
the s-coordinate conversion's mean mass and target mass explicit. All final
candidates are to be rechecked under the newly validated version; the initial
DE results retain their original source identity. The experimental inputs and
shared nuclear response formula are unchanged by this follow-up.

## Numerical follow-up and bounded recovery

Candidate-level nuclear interpolation has a separately predeclared 1e-3
pointwise relative-rate tolerance. Failed checks are retained. Refining the
unchanged density tables changes their hash and invalidates the corresponding
signal cache, without changing experimental observations or backgrounds.
This sampled tolerance is not a uniform guarantee for all F vectors near zeros.
Finalists, rather than just response components, require their own checks.

The initial legacy run and its first recovery were interrupted to share detector
buffers and remove excessive BLAS threading. All 424 reserved objective calls
from those attempts remain charged. Completed cells are reused, and only the
interrupted cell is restarted. The legacy chain has a new total ceiling of900,
within the original1500 combined budget. The interrupted extended refinement is
charged separately before two bounded77-call refinements are allowed. Different
versions, incomplete rows and budgets are recorded, not erased or counted as
finished optimizations. Search/recheck scripts now cap BLAS threads before NumPy
initialization.
