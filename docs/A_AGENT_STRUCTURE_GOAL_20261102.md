# Restore agent structural choice in A

The user's intended A is an agent that selects amplitude structures and proposes
one parameter seed, followed by deterministic DE. The completed A400 campaign
instead used a score-independent fixed support/degree/pole schedule. Preserve
that historical control; do not describe it as adaptive structural discovery.

## Authorized correction and boundaries

- Add an explicitly versioned, opt-in A protocol with agent-selected native
  covariants, allowed polynomial degrees, registered scalar t poles, and seed.
- Before structural preferences are allowed to concentrate the allocation,
  require recorded broad category coverage. Category coverage is not exhaustion
  of all combinations or evidence of physical exclusion.
- The user selected **54 startup categories**: three spins times three branches
  times six classes (pure contact single/multiple, pure pole one/two, mixed
  single/multiple contacts with one or two poles). Keep this choice explicit in
  the immutable configuration. It is category coverage, not all combinations.
- Startup and at least every fourth subsequent proposal are exploration.
  Exploration selects an under-covered category independently of q; the agent
  still chooses the concrete structure within it. It must not silently receive
  a fixed support, polynomial degree pattern, or a preselected champion.
- On exploitation proposals, the agent may choose the spin, scattering branch,
  contact support, degrees, and registered pole count. It may revisit promising
  structures only after the coverage requirement has been met. It explains its
  choice using this run's results and physical reasoning, without inventing
  outcomes for unevaluated theories.
- A parameter batch keeps the existing 400-attempt DE allocation (25 initial
  points including one agent seed, up to 15 generations, accounted broad fill
  on genuine early convergence). Structural exploration is a separate quota;
  do not claim that 25% of DE trial points are independent broad draws.
- Invalid proposals consume their calls but do not complete a coverage cell.
  Full attempted batches and scored evidence have separate counts. Numerical
  and unsupported outcomes remain explicit and do not acquire exclusion scores.
- New protocol/config/source hashes prevent resuming a fixed-schedule A run as
  though it had always been adaptive. Keep historical results and budgets intact.

No new paid campaign, cluster submission, C change, or automatic monitoring is
authorized by this correction. Any future launch must have an explicit budget,
fresh full validation and matching/pole/fixed-forward checks, and an isolated
output with source/input-bound preparation.

## Scientific invariants

Amplitude-first construction, the finite theory registry and parameter bounds,
data, backgrounds, response, nuclear matching, unitarity, and q-first scoring
are unchanged. No loops or new theoretical sectors are introduced. The physics
evaluator remains 0.28.2. Experimental results remain `approximate_recast` with
`global_pvalue=null`; q and reward are always paired for the same candidate.

Dataset hash:
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.

## Acceptance checks

1. Actual native proposals choose different supports/degrees within the same
   eligible cell, including the old champion's structural configuration without
   importing its fitted parameters. Existing bounds/gates still reject invalid
   constructions.
2. Startup coverage and later exploration cannot be bypassed by a high score,
   format failures, altered metadata, premature revisits, or forged history.
3. Exploitation can choose a different spin/branch and structure from the
   coordinator's example, and the native evaluator receives that exact choice.
4. Provider payload instructions and schema convey these permissions faithfully;
   no residual matched-schedule instruction overrides them.
5. Synthetic graph tests cover accounting, immutable records, resume, and old
   A/C compatibility. Tests make zero real provider calls. No scientific score
   is inferred from these fixtures.
