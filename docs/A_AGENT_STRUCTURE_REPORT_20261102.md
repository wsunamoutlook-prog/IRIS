# A structure-selection correction — 2026-11-02

The completed A400 campaign precommitted contact IDs, polynomial degrees and
pole counts. Its agent proposed continuous seeds only. This was a matched
parameter-search control, not the agent-driven structure discovery the user
intended. Historical records and the historical runner remain intact.

## Implemented behavior

The new opt-in `agent_structure_v1` protocol and
`cluster/a_agent_structure.py` give the agent explicit top-level family and
branch selection, native contact/degree selection, registered pole choice,
and one numerical seed. The standard native compiler and physical evaluator
still validate the selected candidate. DE still uses 25 initial points and
up to 15 generations, with a total allocation of 400 attempts per valid batch.
The model's structure choice is recorded with the immutable request-context
hash, and is the choice actually passed to the evaluator.

The user selected 54 coverage categories:

- Three spins and elastic/endothermic/exothermic branches.
- Pure contact: single or multiple contact terms.
- Pure pole: one or two registered scalar t poles.
- Mixed contact/pole: single or multiple contact terms, with one or two poles
  permitted in either mixed category.

Each category needs a complete attempted batch before preference concentration.
An invalid proposal consumes its call and does not satisfy coverage. A complete
unscorable batch is an attempted category, explicitly distinct from scored
evidence; numerical failure or missing response never means physical exclusion.
If the authorized budget ends before coverage, the program does not extend it.

After coverage, the agent may choose any category, including a different spin
or branch from the coordinator's example. Proposal indices 1 modulo 4 remain
exploration; that schedule cannot be reset by failed proposals or high scores.
Exploration chooses an under-covered category, then lets the agent choose an
unseen concrete structure within it. When a category's declared signatures are
exhausted (notably a fixed number of pure poles), explicit parameter revisits
are allowed. Elsewhere, old signatures require explicit revisit provenance on
exploitation turns. No category/signature count establishes physical completeness.

The 25% floor concerns **structural proposal turns**. It is not a claim that
25% of all DE trials are independent uniform parameter draws: each 25-point
initial population contains one agent seed and 24 broad draws; later points
are DE trials, with labelled broad fill after genuine early convergence.

The provider's actual outbound system instructions and JSON schema have a
separate opt-in path. They explicitly permit these choices and no longer impose
the matched experiment's fixed-support instruction on the new protocol.

## Context capacity

An extra offline 99-round/max-contact fixture exposed a 315,561-byte request
above the unchanged 300,000-byte limit. The original failed stress receipt is
retained. A transport-only shared-value encoding has been checked separately:
identical JSON containers in the selected recent/best memory and full structural
scoreboard can be referenced from an explicit value table. Every number, error,
record, array element and ordering is restored exactly, with the original
context hash checked. This does not change which historical records are selected
or change the scientific score. The driver applies this only to the new A
request, with an 8,000-byte envelope reserve. If an exact representation still
cannot fit, it stops before reserving a provider call or parameter work.

The integrated 99-round, 52-contact synthetic fixture is 395,301 bytes before
encoding and 146,096 bytes afterward; all 99 scoreboard records, selected
recent/best memories and full diagnostics survive an exact byte round trip.
The original 315,561-byte overflow fixture also reduced to 126,396 bytes in the
isolated prototype. These are payload sizes, not new physical results.
The codec and its tests live in the cluster/transport layer; driver hashes bind
it separately from the core source fingerprint. The final transport regression
includes the actual outbound provider envelope with a fake, offline transport.

## Verification results

- The 103-case related regression run passed, covering the new protocol and
  historical A/C behavior, accounting, transport and resume. An earlier run
  passed 95 cases but could not execute seven process-pool cases because the
  local environment denied worker-process permissions. Both XML reports are
  retained; the permitted rerun passed all 103.
- Final driver/history integration: 18 tests passed in
  `benchmarks/A_agent_structure_20261102/history_transport_final_v2.xml`.
  This overlaps the 103-case suite and must not be added as independent coverage.
  An earlier version of the new overflow test expected a returned error summary;
  the runner correctly raises before the call. The test now checks that exception
  and the absence of any work reservation. The earlier failed XML is retained;
  no production guard was relaxed.
- The first focused iteration exposed two fixture mistakes (a deliberately
  current proposal mistakenly checked against round-one metadata, and a fake
  provider response missing its required model field). They were corrected;
  the stale-metadata/model checks were retained.
- The new summary correctly labels its main arm as A. Complete current-core
  validation passed **1,849 tests, zero failures, zero skips**, with all collected
  cases accounted for and the source unchanged. Its immutable result is
  `logs/validation_runs/20261102T070449Z_e9ac3c77/summary.json` (19m 05s;
  1,591 parallel cases and 258 internal-pool cases). The final driver/transport
  changes have the separate 18-case regression above; the two layers are bound
  by `final_source_manifest_v2.json`. They are not a live-provider quality test.
- Core source hash:
  `392d91e2d1ae6209846fbb92b2b957e8158987776113684c07d43766d28392ee`.
  The audit and retained failure/pass receipts are under
  `benchmarks/A_agent_structure_20261102/`; `verification.json` records the
  tested source/driver hashes, checks and zero new real calls/search points.
- Tests cover two distinct structures/degrees in the same exploration category,
  legal construction of the old champion's structural pattern without its
  fitted parameters, full category progression, evidence/outcome separation,
  rejected-call accounting, late cross-spin choice through the real graph,
  request/selection provenance and prevention of incompatible resumes.

All test scores are synthetic fixtures. This change runs no real provider call
and reports no new experimental candidate or improvement in q.

## Frozen science and deployment boundary

Data, backgrounds, detector/nuclear response, theory registry, coefficient/mass
bounds, matching and unitarity gates are unchanged. The evaluator remains
`deterministic-evaluator-0.28.2`; experimental inference remains
`approximate_recast`, `global_pvalue=null`.

Dataset hash:
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.

No cluster job was submitted, no paid search was started, and no automation
was enabled. Existing completed A and ongoing/archived C outputs were not
modified. A future physical campaign needs a separately authorized budget,
fresh current-source validation and matching/pole/fixed-forward preparation,
and a new output/contract. The previous 100-call budget is not renewed here.
