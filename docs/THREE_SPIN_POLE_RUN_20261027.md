# Three-spin contact + scalar-pole search

The current `multi_spin_search` CLI defaults to `--interaction-space contact_pole`.
Use `--interaction-space contact` for the previous contact-only comparison.
The internal `theory_scope=three_spin_contact` identifies the existing three-spin
coordinator; the separately serialized `pole_search` flag selects its expanded
grammar. It is not a statement that a pole candidate is a contact amplitude.
Old checkpoints are not migrated, and new source/config hashes prohibit resume
into a different interaction space. No live/cluster campaign was started here.

## Actual finite amplitude

For each N=p,n and a declared spin/elastic-or-transition sector,

```
M_N = G_ref sum_alpha (c_alpha0^N + c_alpha1^N x) C_alpha
      + G_ref Lambda_ref^2 sum_r Jhat_chi,r Jhat_N,r / (M_r^2-t),
x = -t/Lambda_ref^2, Lambda_ref = 0.25 GeV, G_ref = 1e-8 GeV^-2.
```

The contact catalog and its per-entry derivative/matching bounds are unchanged.
At most two explicit scalar t-channel mediators are added. Contact-only (C),
pole-only (P), and coherent mixed (CP) amplitudes are allowed. The pole is never
replaced by a finite polynomial. No matching contact Taylor series is silently
added; independently chosen contacts are independent local remainders.

For Dirac external states, Jhat_chi = ubar'(d_s+i d_p gamma5)u and
Jhat_N = ubar'(n_s+i n_p gamma5)u. A single mediator has an outer-product S/P
residue, not four independent residues. Dark endpoints are shared by p/n.
Scalar external states use (m_in+m_out)*d_s at their endpoint. Vector external
states use -(epsilon_out* . epsilon_in)*(m_in+m_out)*d_s. Bosonic dark_p is zero.
These mass factors specify the inherited normalization, not an inferred UV
relation. Generic vector mediators and Q/other vector endpoint structures are
not newly certified by this search.

Per-pole mediator mass is logarithmic on 0.01..1000 GeV. Endpoint coordinates
are real in [-4,4]. For native Dirac cards, each endpoint is multiplied by
sqrt(G_ref)*Lambda_ref = 2.5e-5; bosonic native cards already contain the common
G_ref*Lambda_ref^2 factor. This defines an explicit finite prior, not fundamental
coupling limits or measured individual couplings. One common fitted amplitude
scale multiplies the entire candidate; its feasible interval is set by the
unchanged hard unitarity policy. Single-exchange endpoint rescalings preserving
their products remain redundant.

## Search and feedback

Initial spin shares remain one third each. Every spin/branch cycles C/P/CP in
forced slots, with one/two-pole slots subsequently interleaved; after startup at
least one in four slots is forced exploration. B/C may choose C/P/CP and its
support freely in exploitation. This does not claim equal independent-theory
prior mass: contact cardinalities and physical pole blocks are distinct counts.
D has precommitted class/support/parameter draws, no history or API.

C directly proposes numerical batches. A/B/D optimize all declared continuous
coordinates, including mediator masses and factorized endpoints, with DE.
The compact wire format appends seven numbers per pole after the contact
coefficients: mediator mass, dark S/P, proton S/P, neutron S/P. `pole_support`
declares [] / [phi0] / [phi0,phi1]. No missing values are inferred. All points in
one batch share contact support/degrees and pole slots; C/P/CP can change between
proposals. The 25% broad parameter budget is preserved.

Memory retains exact native-evaluated pole coordinates as well as contact
coefficients. A pole mass/coupling change is not labeled an unchanged amplitude
or an isolated contact-sign probe. Full point/likelihood-bin records, numerical
failures and missing-response feedback remain available. Mock provider responses
are scripted tests, not a measured AI search capability.

## Physics boundaries

The same GCN densities, rare-isotope policy, detector tensors, events, measured
backgrounds, halo, population convention and likelihood are used for C/P/CP.
Propagators are carried into the native matched currents before squaring, so
contact-pole, pole-pole and p/n interference are retained. There is no fallback
to a historical Helm-only signal model for pole candidates.

Each point still undergoes native matching and finite-domain coupled-channel
tree unitarity. A light mediator can require angular resolution beyond the
current finite partial-wave implementation: that is numerical_unresolved, not
a physical exclusion. A finite Born benchmark does not certify every mediator
mass, mixture, dark mass or splitting. The declared hard tolerances are unchanged.

Loops, massless exchange, s/u exchange, general mediator spin, all self-conjugacy
sectors and full many-body/UV completion remain outside this added grammar.
LZ remains approximate_recast, official_reproduction=false, global_pvalue=null.

## Local commands

Run from the repository root. Default modes below make no real API calls.

```sh
.venv/bin/python -m dm_discovery.multi_spin_search --arm C --mode mock \
  --interaction-space contact_pole --rounds 27 --point-budget 216 \
  --batch-size 8 --workers 2 --output benchmarks/pole_mock_next
```

Before a physical search, validate the current source and create both finite
contact inventory and independent pole certificate (use new output directories):

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m benchmarks.three_spin_joint_inventory_20261025 \
  --workers 2 --output benchmarks/contact_inventory_next
.venv/bin/python -m benchmarks.three_spin_pole_checks_20261027 \
  --output benchmarks/pole_certificate_next
```

Then a bounded scripted physical run can use `--mode physical`, `--inventory
benchmarks/contact_inventory_next` and `--pole-certificate
benchmarks/pole_certificate_next`. Every physical C/P/CP run requires a passed
current-source certificate; absent/stale certificates stop before dispatch.
This is still not a real AI call. Real Claude mode retains its explicit live
opt-in, private credential and authorized finite API budget requirements.
