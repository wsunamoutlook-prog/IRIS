# On-shell reduction and matched contact expansion — 23 October 2026

## Verified scope

This continues `bootstrap/amplitude-consistency`, amplitude-first at the
Dirac dark-particle / point-nucleon level. No new Lagrangian or experimental
input. Evaluator: `deterministic-evaluator-0.25.0`. Source:
`a42e86226dbf690e1aa10d883f7868520f0830b743e08632b1222f1421578a37`.

| Object | Before this audit | Current result | Meaning |
|---|---|---|---|
| Raw d<=8 tensor contractions | 714 | Preserved | A redundant spanning construction, not independent operators |
| Tensor-canonical representatives | 240 | Exact EOM/Gordon/dual-Gordon rewrites recorded | All mass dependence is explicit |
| All-mass zero representatives | Not all reduced | 28 | Exact rewrite zeros; not numerical small-value deletion |
| Bare regular remainder tensors | Not reduced | 48 = 10+16+22 with 0/1/2 momenta | Still redundant; NOT a minimal SCT quotient |
| Old SS,SP,PS,PP,VV,VA,AV,AA,TT | Available | All retained exactly | Including permitted t-linear dressing |
| Finite matching admission | Nine named constructions | 45 elastic, 39 endothermic, 39 exothermic tensors | Every trial still repeats matching and hard unitarity gates |

## Exact rewrites versus finite numerical evidence

The rewrite uses the on-shell Dirac equations and four-dimensional tensor
identities. Convention: metric (+---), P=i gamma5, T=sigma, k=p1+p3,
l=p2+p4, q=p1-p3, and each explicit q in the construction carries i.
All explicit momenta are divided by Lambda_ref. With ma/mb the dark incoming/
outgoing masses, the rules include k.q=(ma-mb)(ma+mb), l.q=0,
k²=2(ma²+mb²)-t, l²=4mN²-t and
k.l=2s+t-ma²-mb²-2mN². Own-line V/A contractions use the unequal-mass Dirac
identities; contracted T and epsilon*T are reduced with Gordon and dual-Gordon
identities. Signs, phases, reference powers and every intermediate rewrite
are stored in `relations.json`; no numerical fit is used to infer a relation.

The independent Weyl-spinor implementation is
`benchmarks/bootstrap_reference_20261023.py`, distinct from the native gamma
representation. The full-spin test covers elastic, unequal-mass forward and
inverse, forward/backward scattering and threshold points. Predeclared
amplitude tolerance: absolute 2e-13 plus relative 2e-10 times the reference
matrix norm. All 1440 comparisons passed. Largest
absolute matrix error: 4.8535538e-13; largest error/tolerance: 0.042540765.
A large relative error on a zero reference is not hidden by this reporting.

There are 576 individual NR matching tests: masses 1,50,1000,100000 GeV and
splittings 0,+100,-350 keV. 492 passed and
84 remain explicitly unsupported. Independent NR
checks compare complete spin matrices at three off-grid (q,v) points, not
only spin-summed rates. The maximum accepted independent NR remainder is
0.05348027 versus the unchanged 0.10 acceptance ceiling. This is a finite
free-nucleon truncation check, not a 10% nuclear or experimental error claim.

These calculations are `synthetic_test`, no data fits or paid LLM calls.
They do not independently validate nuclear many-body form factors or the
approximate experimental background model. The exact derivations and finite
numerical checks are separate evidence; no complete Fierz/Schouten quotient
has been established.

## What still cannot be scored

The three elastic exclusions are epsilon(V_chi,V_N,k,l), the crossed
TT*k*l contraction and (A_chi.l)(A_N.k). The first is elastic-null and needs
an exact sector quotient; it is NOT identically zero for unequal dark masses.
The other two require higher intrinsic-velocity nuclear currents, not an O1
replacement. Six more tensors fail the minimal nonelastic matching: mixed
AV/VA epsilon*k*l, VV epsilon*k*q and epsilon*l*q, and crossed V*T*k / T*V*l.
They require explicit additional delta terms / transition jets.

An analytic sector check explains why the epsilon(V_chi,V_N,k,l) example must
not be deleted globally. Write V_chi=ubar_b gamma u_a and V_N=ubar'_N gamma u_N.
The exact external equations give

\[
 q\cdot V_\chi=(m_a-m_b)S_\chi,\quad
 q\cdot V_N=q\cdot\ell=0,\quad
 q\cdot k=(m_a-m_b)(m_a+m_b).
\]

When ma=mb and q is nonzero, all four vectors V_chi,V_N,k,l lie in the
three-dimensional subspace orthogonal to q. Their epsilon contraction vanishes
for every resolved spin component, not merely after summing spins. The q=0
limit follows continuously. For unequal masses that argument no longer holds.
For q² nonzero, projecting the four vectors orthogonally to q instead gives

\[
 \epsilon(V_\chi,V_N,k,\ell)
 =\frac{m_a-m_b}{q^2}
 \left[S_\chi\epsilon(q,V_N,k,\ell)
 +(m_a+m_b)\epsilon(V_\chi,V_N,q,\ell)\right].
\]

This is an exact *correlated-coordinate* identity; its apparent q² denominator
does not create a mediator pole in the original local epsilon contraction.
The implementation retains the regular tensor and excludes its unresolved
NR transition match. It does not evaluate this rational expression near q=0
or treat an elastic numerical zero as a zero in all mass sectors.

General s dressing, further nuclear velocity/tensor responses, arbitrary
complex transitions, additional diagonal channels and generic loop matching
are not supplied by this adapter. The full framework retains pole and cut
classes; this comparison isolates the local contact expansion.

## Search and statistical interpretation

The agent chooses active regular constructions, allowed degree and initial
parameters. DE fits the continuous parameters under the frozen physical gates.
For n explicit momenta, n+2*degree<=2; zero-momentum tensors can have constant
plus linear t functions. Real p/n coefficients are independent in [-4,4].
Lambda_ref=0.25 GeV; G_ref=1e-8 GeV^-2; signal strength is profiled only below
the existing unitarity cap. Mass 1--100000 GeV is logarithmic; elastic is a
separate branch, endothermic delta is a fraction of the mass-dependent halo
ceiling, and exothermic delta spans [-200000,0) keV in asinh coordinates.
The fixed halo and conditional incoming fraction do not predict relic density
or excited-state survival.

Old-nine and expanded arms have separate current-run memory, no historical
best-fit seeds, and the same 500-point upper DE budget (25 population,19
generations). At least one proposal in four uses unbiased independent support
switches; it does not force unseen physical equivalence classes. Different
coordinate dimensions and redundant priors matter: this small ablation does
not prove either optimizer is superior or that a global optimum was found.
Raw q, complexity cost, reward, attempted/scored/failed counts and full bin
feedback are retained separately. `global_pvalue=null` throughout.
The final raw-q winner in each arm is scheduled for a fresh evaluator/ledger
replay and independent null/signal nuisance starts, with predeclared q tolerance
1e-5. Those checks are not yet completed and do not overwrite search scores.

The Claude Messages adapter is isolated from the old OpenAI campaign. Its
40-call reservation journal is the authoritative API counter; the reused
physical WorkLedger counts DE/physics/profile work, not Claude calls. The
paired driver reuses the native evaluator, optimizer and durable journals;
it is a bounded comparison coordinator, not a new general LangGraph provider.
Unknown API outcomes are never automatically retried. Ordinary candidate
failures continue; authentication or infrastructure failure pauses paid work.

## Execution evidence

- Goal and policy: `docs/LOCAL_ONSHELL_MATCHING_GOALS_20261023.md`.
- Exact identities and inventory: `benchmarks/contact_onshell_matching_20261023_v2/`.
- Production bridge: `src/dm_discovery/contact_adapter.py`.
- New tests: `tests/test_contact_onshell.py`, `test_contact_claude.py`, `test_contact_search.py`.
- Full local validation: **1520 passed, 0 failed, 0 skipped**, 844.82 seconds,
  under the source hash above. Saved in `benchmarks/contact_validation_20261023/`;
  preceding validation logs were preserved separately.
- Full coordinator synthetic mock: two rounds per arm, exact replay without
  new work, then continuation to three per arm; six mock requests and zero
  real API requests. Evidence: `benchmarks/contact_deployment_20261023/coordinator_mock_resume.json`.
- Cluster job submitted: **7870089**, 8 CPUs,32 GB,72 hours.
- Isolated deployment: `/oscar/scratch/wsun47/aimplitude_contact_compare_20261023_v0250/`.
- Job stages: full regression → independent inventory → fixed forward controls
  → mock/resume → at most 40 real Claude proposals, 20 per arm.
- Latest check: job **RUNNING** on node1710, elapsed6:48, cluster full validation
  still in progress; **0 real proposal reservations, 0 completed search rounds**.
  Startup checks are gates, not evidence that the real search has completed.
  The verified deployed comparison-driver SHA256 is
  `fc70889975d7e405f01090c471709547749607c11229e57f1a3f9124124fc5cf`.

Frozen dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Frozen background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
Experimental results remain `approximate_recast`.

## User-directed budget continuation

The user subsequently requested 100-point screening and 500-point refinement
of the top five. To retain the paired comparison, each arm selects five by
raw q, without extra proposal calls. The new-policy DE cap is 9000 points,
plus explicitly recorded legacy excess from the first already-running round.
Only the first 100 points of that legacy proposal enter new screening memory
and selection; its response and full original journal are preserved.

The implementation is isolated in `benchmarks/contact_two_stage_20261023.py`;
production source/evaluator/data/background/unitarity are unchanged. The
existing 1520-pass full-validation fingerprint still matches. The new driver
and existing contact regressions passed **46 tests in 10.56 seconds**,
including full synthetic screening/refinement, resume without duplicate work,
prefix isolation, and carrying the global 40-call cap across migration.

Continuation job **7873176** was submitted with 8 CPUs and a 72-hour limit,
dependent on job 7870089 finishing its current round safely. Submission status
was **PENDING (Dependency)**. Output:
`/oscar/scratch/wsun47/aimplitude_contact_compare_20261023_v0250/claude40_screen100_top5`.
No new physical or significance claim follows from this scheduler change.
