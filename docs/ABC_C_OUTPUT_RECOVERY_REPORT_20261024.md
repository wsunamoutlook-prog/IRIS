# C-only output and checkpoint repair

## Changes and invariants

The C continuation is Slurm job **7904704**, with 8 CPUs and 32 GB. The original
C job 7903739 and its `run_C` directory are preserved. The continuation directory
is `/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260/run_C_output_v1`;
it contains the original ledger, immutable work/round/point records and graph
checkpoint. It continues at proposal 4, rather than starting a new search.
A/B jobs 7903737 and 7903738 were neither edited nor resubmitted.
For subsequent queries, resolve C through `C_output_recovery_submission.json`:
the older generic status command still points at the archived `run_C`. During
continuation, the copied old `summary.json` also describes the old stopped
invocation until the new invocation finishes; use Slurm plus the new ledger and
transport receipts for live status. Account for the pause/recovery gap when
comparing wall-time efficiency; do not treat that gap as physical compute time.

Live verification at **15:37 EDT (19:37 UTC), 24 October**: C was RUNNING and
proposal 4 returned exactly **75 agent points**, `stop_reason=end_turn`, using
**3,306 output tokens**. Its original 25 broad points were then added and
evaluation started. The cumulative ledger showed four provider reservations,
200 reserved point attempts and 129 completed point attempts (100 old + 29 new).
Old round/point files remained byte-identical. A/B were both RUNNING and untouched.
This verifies the repaired real transport, not completion of the 100-round run.

The cumulative ceilings remain **100 proposal calls and 10,000 parameter
attempts**. The first three paid calls and the already evaluated 100 points
remain in the ledger. Thus there are at most 97 further calls. The two invalid
proposals have no invented physical evaluations: with 100 points per subsequent
valid proposal, this particular run can reach at most 9,800 actual attempts.
Slurm rounds time limits to minutes; the replacement job was explicitly reduced
to 71h50m, so its allocation plus the old job's 9m37s stays within the original
72-hour envelope. This adjustment does not add computational or API budget.

Physical amplitudes, parameter bounds, 75 agent + 25 broad points per C batch,
coverage policy, data/background, nuclear responses, unitarity, reward and
likelihood profiling are unchanged. C still uses no DE for physical parameters.
The production source fingerprint remains
`2927355ba0a61956f887991edf46d2d39aaedf0f24e19716a22d578dceb0aee1`.
The supplemental transport/recovery module and its tests have their own explicit
deployment manifest; they are not disguised as unchanged orchestration.

## Failure and fix

The third original response was received and charged, identified the requested
model, and reported exactly 16,384 output tokens; the old transport rejected it
as incomplete. Its raw stop reason was not retained, so the archived metadata
does not by itself distinguish every possible incomplete-response cause.
The repeated long-form 75-point JSON was an avoidable output-size risk.

The revised C wire format declares an ordered shared support once and supplies
75 numeric rows. Each row contains mass, splitting coordinate and the four
original p/n constant/linear coefficients per shared tensor. The deterministic
decoder reconstructs the same JointProposal. No interpolation, coefficient
clipping, hidden fitting, missing-point padding, or executable model text is
allowed. The existing schema, symmetry, physical and budget checks still run.
For the actual successful round-2 parameters, compact JSON is **3,562 bytes**
instead of **18,233 bytes**, without changing any numerical values. The output
token ceiling stays 16,384 and one proposal remains one metered API request.

New responses retain safe stop metadata. A known `max_tokens` rejection is
recorded as an invalid, unscored proposal and fed back; its charged call is
consumed before advancing. It is never partially scored or silently retried.
Unknown transport outcomes, unexpected model identities and unresolved work
still stop dispatch rather than risking duplicate billing.

The real-checkpoint rehearsal also exposed a separate round-4 context-length
bug: the coordinator counted whitespace-expanded JSON, trimmed history, then
appended its memory receipt. The C deployment now accounts for compact JSON,
with a 4 kB reserve for the later receipt and wire instructions. This changes
only C's serialization/size accounting, not the process-wide JSON module, parsed
numbers, saved physics records or the original 300,000-byte transport ceiling.
All current bin-feedback arrays remain present. Memory selection can retain a
different number of retrieved points within that same declared byte budget.
The verified continuation context is **289,239 actual wire bytes**.

## Recovery evidence

- **65 tests passed locally and 65 on Linux**: wire/full parameter equivalence,
  strict malformed-data rejection, known versus unknown transport failures,
  terminal-checkpoint advancement, unchanged old artifacts, cumulative budgets,
  finished-run replay and serial/parallel equivalence.
- Current-source full validation was already **1608 passed**; its fingerprint
  is unchanged. The new deployment checks are additional to that record.
- A full offline 100-proposal recovery exercise retained the three initial
  attempts and the 100 old points, evaluated 9,800 total points under the
  10,000-point ceiling, performed zero DE points and zero real API calls, and
  issued no extra calls when replayed again.
- On a copy of the actual stopped C checkpoint, **340 old work/point/round
  JSON artifacts remained byte-identical**. The ledger stayed at 3 calls and
  100 points. The graph reached proposal 4 and stopped before transport;
  the previous best **q=7.951251354438909** was unchanged. All bin feedback was
  hash-checked and retained. This rehearsal made no physical recomputations or
  new API requests.

The first failed development checks and the original stopped-run archive are
retained. No test fixture result is used as an experimental score.

## Artifacts and status

Local evidence: `benchmarks/abc_C_output_recovery_20261024/`:

- `C_stopped_7903739.tar.gz`: complete original stopped-run snapshot;
- `actual_checkpoint_verified.json`: real-checkpoint no-API rehearsal;
- `budget_verified/summary.json`: current-script 100-call synthetic recovery;
- `focused_final.xml`, `C_output_preflight.xml`: local/Linux tests;
- `C_output_recovery_manifest.json`: supplemental hashes and original ceilings;
- `C_output_recovery_submission.json`: replacement job and continuation path;
- `encoding_size_comparison.json`: actual parameter serialization comparison.
- `C_output_live_verification.json`: real round-4 response and preserved-history
  evidence; `C_output_recovery_7904704.xml` records 65 further startup passes on
  the allocated compute node.

On the cluster, `run_C_output_v1/output_recovery_v1/` records the exact old
checkpoint, failure hash, unchanged contract and ledger counts before the
explicit transition. `compact_transport_v1/` records each new request's encoding
and safe response receipt. The original failure remains in round 3.

Results remain `approximate_recast`, with `global_pvalue=null`. Repairing
transport does not establish search superiority or a physical interpretation.
