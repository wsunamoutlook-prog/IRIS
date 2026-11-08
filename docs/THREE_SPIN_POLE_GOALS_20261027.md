# Add explicit poles to the current three-spin A/B/C/D search

## Authorized scope

Continue the existing amplitude-first project. Add registered tree-level scalar
t-channel exchange to the current unified spin-0, Dirac spin-1/2 and massive
spin-1 searches. Preserve an explicit contact-only control. Do not launch live
API calls or cluster campaigns, edit the open note, change experimental inputs,
or replace historical runs/rankings. Loop integration is deferred.

## Finite construction

M_N = M_contact,N + sum_r J_chi,r J_N,r / (M_r^2 - t).

Permit contact-only, pole-only and coherent mixed candidates. Start with at most
two scalar mediators. Each has a log mass in [0.01, 1000] GeV (the previously
declared finite pole envelope), shared dark couplings and independent p/n S/P
couplings. Dirac dark endpoints admit S/P; scalar and vector endpoints use the
registered scalar-density / polarization-I construction. These are not arbitrary
mediator spins, s/u poles, real-species completions or all 4/16/36 directions.

Use explicit, documented reference-normalized endpoint coordinates in [-4,4],
not independently chosen residues. Preserve factorization, inverse-channel
relations, exact propagators and all existing matching/normalization/unitarity
gates. Contact coefficients describe independent local contributions: do not
automatically add the Taylor expansion of the same mediator. Endpoint rescaling
degeneracy and reference normalization are not measured separate couplings.

## Integration requirements

- Record the interaction-space choice in config, provider schema, hashes and
  checkpoints. Old contact configurations remain available, never migrated.
- In forced exploration, cover C/P/CP for every spin/kinematic branch and retain
  at least 25% exploration. B/C can select the class in exploitation. D receives
  no history. Initial spin allocation and q objective remain unchanged.
- Propagate pole masses and endpoint coordinates through exact compact provider
  transport, C batches, A/B/D DE coordinates, memory, relationship checks,
  failure feedback, workers and resume. No hidden numerical parameter guessing.
- Retain the current experimental event data, backgrounds, detector response,
  halo, incoming-population conventions and hard unitarity policy. Missing
  nuclear matching, unresolved integration and physical failures stay distinct.
- Use the same nuclear-density dispatch for contact and exchange contributions;
  do not silently revert pole candidates to an older nuclear model.

## Verification before any larger search

1. Independent full-spin scalar-exchange Born reference for all three spins,
   p/n, elastic and +/-100 keV transition controls: relative matrix tolerance
   2e-10 away from zero, absolute tolerance 1e-18. Check inverse channels and
   residue factorization; verify a heavy-mediator contact limit independently.
2. Per-spin finite matching controls; unsupported cases remain named gaps.
   Serial/worker predictions and contact+pole coherent sums must agree.
3. Adversarial schema, stale contract, mass bounds, contact-only rejection,
   exact transport, recorded pole parameters, memory and resume tests. At least
   one mock C/P/CP cycle in every A/B/C/D arm; zero real API calls.
4. Run repository validation before any physical parameter search. Fixed-model
   non-search diagnostics may run alongside that suite, but delivery requires
   both to pass for the same source. Preserve all previous validation artifacts.
   Perform finite fixed-model forward/likelihood
   controls on unchanged inputs; do not label mock q as experimental evidence.
5. Save actual commands, outcomes, source/input hashes and limitations. Increment
   the evaluator contract for the expanded search; invalidate old score/resume
   reuse. All data results remain approximate_recast, global_pvalue=null.

Completion requires a usable proposal-to-score path, not merely an Exchange
schema or passing amplitude examples. Report any remaining blockers explicitly.
